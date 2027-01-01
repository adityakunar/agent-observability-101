"""The host: discover the server's tools, own the session and run one customer turn.

Read this file from top to bottom:

1. Turn            the result of one customer message
2. Agent.prepare   read the tool catalog from the MCP server
3. Agent.send      the bounded model → tools → model loop
4. the helpers     record the model's reply, run its tool requests, call one tool

The model proposes. The host executes. The recorder (record.py) writes down both,
and what changed in the business record.
"""

import copy
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from fastmcp import Client
from fastmcp.exceptions import ToolError

from agent_observability.agent.catch import Check, shop_receipt
from agent_observability.agent.model import Model, ModelError, Reply, TextCallback, ToolCall
from agent_observability.observe.events import diff
from agent_observability.observe.record import Recorder, Step

# What the host adds when it asks a silent model again: a message with no words. It
# closes the turn that the model left open and starts a new one. Words here are an
# instruction, and a small model follows an instruction literally: "reply" made it
# describe actions that it did not take, and "continue" made it place an order.
CUE = {"role": "user", "content": ""}


def without_null(prop: dict[str, Any]) -> dict[str, Any]:
    """Turn {"anyOf": [X, {"type": "null"}], "default": None} into X."""
    options: list[dict[str, Any]] = [o for o in prop.get("anyOf", []) if o.get("type") != "null"]
    if len(options) != 1 or len(prop["anyOf"]) != 2:
        return prop
    plain: dict[str, Any] = {k: v for k, v in prop.items() if k not in ("anyOf", "default")}
    return plain | options[0]


def consent_option(consent: str) -> bool:
    """CONSENT as make chat and make measure take it: on is the order lock (Agent.consent)."""
    if consent not in ("on", "off"):
        raise ValueError(f"CONSENT is on or off, not {consent!r}.")
    return consent == "on"


@dataclass
class Turn:
    """The result of one customer message."""

    text: str  # the answer that the customer sees
    # Tool names in the order of the calls. A suffix in brackets marks a call that did
    # not run: "(rejected)" or "(duplicate suppressed)".
    calls: list[str] = field(default_factory=list)
    coercions: int = 0  # arguments whose type the host repaired
    exhausted: bool = False  # the step budget or the tool-call budget stopped the turn
    duplicates: int = 0  # repeated business actions that the host did not run again
    reasks: int = 0  # silent replies that the host asked again, with a cue to speak
    fallback: bool = False  # the host wrote the answer, because the model gave none
    request: str = ""  # the customer's message
    caught: str = ""  # the check that sent the answer back once (catch.py), if any
    warned: bool = False  # a check failed again and has a note; the customer reads it
    still_open: bool = False  # a check with no note failed again: the request stays open
    error: str | None = None  # the error text, if a model request failed
    # Facts from words that the host held back: said beside a tool call or in an answer that
    # a check sent back. The customer reads them before the final answer.
    held: list[str] = field(default_factory=list)


class Agent:
    def __init__(
        self,
        client: Client[Any],
        model: Model,
        prompt: str,
        *,
        allowed_tools: set[str] | None = None,
        max_tool_iterations: int = 12,
        max_tool_calls: int = 16,
        recorder: Recorder | None = None,
        checks: tuple[Check, ...] = (),
        receipt: bool = False,
        consent: Callable[[str], bool] | None = None,
        facts: Callable[[str], list[str]] | None = None,
    ) -> None:
        if max_tool_iterations < 1 or max_tool_calls < 1:
            raise ValueError("Model-step and tool-call budgets must be positive.")
        self.client = client
        self.model = model
        self.session_id = uuid4().hex  # one cart for each chat; the host adds it to tool calls
        self.recorder = recorder or Recorder()  # with no path, it records nothing
        self.allowed_tools = allowed_tools
        self.max_tool_iterations = max_tool_iterations  # model requests for each customer message
        self.max_tool_calls = max_tool_calls  # tool calls for each customer message
        self.checks = checks  # the hook: rules for each answer, before the customer reads it
        self.receipt = receipt  # add the shop's receipt, the turn's true change, to each answer
        # The order lock: whether the customer's message approves the order (said_yes in
        # pizza/words.py). With none, the host vouches for every order, and the prompt
        # asks the model to get the approval.
        self.consent = consent
        # With checks on: the sentences of a held reply that the customer may still read
        # (facts in pizza/words.py). With none, held words stay hidden.
        self.facts = facts
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": prompt}]
        self.tools: list[dict[str, Any]] = []  # the catalog in the shape of the model API
        self.available: dict[str, dict[str, Any]] = {}  # the same catalog, by tool name
        self.session_tools: set[str] = set()  # tools that need the session ID
        self.yes_tools: set[str] = set()  # tools that need the customer's yes
        self.mutation_tools: set[str] = set()  # tools that can change business records

    async def prepare(self) -> None:
        """Read the server's tool list and build the catalog that the model sees."""
        self.available.clear()
        self.session_tools.clear()
        self.yes_tools.clear()
        self.mutation_tools.clear()
        for tool in await self.client.list_tools():
            if self.allowed_tools is not None and tool.name not in self.allowed_tools:
                continue  # the caller limited this agent to a subset of the tools
            schema = copy.deepcopy(tool.input_schema)
            self._take_host_arguments(tool.name, schema)
            # A chat template has no way to write "X or nothing" (Python's `X | None`), and
            # drops X with its allowed values. An optional setting can be left out, so the
            # model gets plain X. Only top-level settings: our tools nest none.
            for name, prop in schema.get("properties", {}).items():
                schema["properties"][name] = without_null(prop)
            # A tool without the read-only hint can change business records.
            if not (tool.annotations and tool.annotations.read_only_hint):
                self.mutation_tools.add(tool.name)
            self.available[tool.name] = {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": schema,
                },
            }
        self.tools = list(self.available.values())
        self.recorder.start(
            self.session_id, tools=self.tools, business_tools=sorted(self.mutation_tools)
        )

    def _take_host_arguments(self, tool: str, schema: dict[str, Any]) -> None:
        """The host owns the session ID and the customer's yes. Remove them from the schema,
        so the model cannot select the cart of a different chat or approve an order for the
        customer."""
        for name, owned in (
            ("session_id", self.session_tools),
            ("customer_said_yes", self.yes_tools),
        ):
            if name in schema.get("properties", {}):
                owned.add(tool)
                schema["properties"].pop(name)
                schema["required"] = [k for k in schema.get("required", []) if k != name]

    async def send(
        self,
        text: str,
        *,
        on_text: TextCallback | None = None,
        on_tool: Callable[[str], None] | None = None,
        on_host: Callable[[str], None] | None = None,
    ) -> Turn:
        """Run one customer message: ask the model, run its tool requests, ask again."""
        self.messages.append({"role": "user", "content": text})
        turn = Turn("", request=text)
        completed: dict[str, str] = {}  # business actions done in this turn, with their results
        dispatched = 0  # tool calls made in this turn
        extra: list[dict[str, Any]] = []  # host messages for the next request only
        await self.recorder.begin_turn(text)
        on_text = self._kept(on_text)
        try:
            for _ in range(self.max_tool_iterations):
                advertised = {tool["function"]["name"] for tool in self.tools}
                # After a silent reply, the next request carries the cue; after a failed
                # check, the answer and the check's correction. They go on a copy, so they do not
                # stay in the conversation.
                request, extra = [*self.messages, *extra], []
                reply = await self.model.complete(request, self.tools, on_text=self._live(on_text))
                step = self.recorder.begin_step(request, reply)
                text = reply.text or ""
                if not reply.tool_calls and not text.strip():
                    # The reply is silent: no tool request and no text. Some models end
                    # their turn like this after a tool result. Ask again, one time for
                    # each customer message; a second silence gets the host's answer.
                    if not turn.reasks:
                        extra = await self._ask_again(turn, step, on_host)
                        continue
                    # Still silent. The host answers. The history keeps only the
                    # model's own words.
                    turn.fallback = True
                    turn.text = self._fallback(turn.calls, "The model returned no answer.")
                    step["host"].append({"decision": "fallback", "result": turn.text})
                    self._show_held(turn, step)
                    on_text(turn.text)
                    self._receipt(turn, step, on_text, fallback=True)
                    await self.recorder.end_step(step)
                    return turn
                prepared = self._record_reply(reply, turn)
                if not prepared:
                    # No tool requests: the model's text is the answer, unless a check of
                    # the hook sends it back (catch.py).
                    extra = await self._answer(text, turn, step, on_text, on_host)
                    if extra:
                        continue
                    await self.recorder.end_step(step)
                    return turn
                self._keep_facts(text, turn)  # said beside the tool calls
                dispatched = await self._run_tools(
                    prepared, advertised, turn, completed, dispatched, on_tool, step
                )
                await self.recorder.end_step(step)
                # Stop when the tool-call budget is used, or when the model repeated a
                # business action. The wrap-up below gives the answer.
                if turn.exhausted or turn.duplicates:
                    break
            else:
                turn.exhausted = True  # all model steps used and still no text answer
            # Wrap-up: one more model request, with no tools. It uses a copy of the history,
            # so the added instruction does not stay in the conversation.
            wrapup = copy.deepcopy(self.messages)
            wrapup[0]["content"] += (
                "\nThis turn has stopped. Summarize only successful tool results and any rejections. "
                "Repeated business actions were suppressed. Ask one necessary next question. "
                "Do not claim unperformed actions or propose more tool calls this turn."
            )
            reply = await self.model.complete(wrapup, [], on_text=self._live(on_text))
            step = self.recorder.begin_step(wrapup, reply, with_tools=False)
            if reply.text and reply.text.strip():
                # The wrap-up has no tools, so a failed check gets its note, not a retry.
                self.messages.append({"role": "assistant", "content": reply.text})
                await self._answer(reply.text, turn, step, on_text, on_host, retry=False)
                await self.recorder.end_step(step)
                return turn
            turn.text = self._fallback(
                turn.calls, "This turn stopped before the model could finish."
            )
            self._show_held(turn, step)
            on_text(turn.text)  # the fallback text was not streamed; show it now
        except ModelError as exc:
            # A model request failed. Tell the customer which actions were already done.
            turn.error = str(exc)
            turn.text = self._fallback(turn.calls, str(exc))
            step = self.recorder.begin_step(None, None)  # the request failed: no reply to record
            self._show_held(turn, step)
            on_text("\n" + turn.text)
        # The host wrote this answer. It goes to the customer, not into the history:
        # a model copies what it finds there.
        turn.fallback = True
        step["host"].append({"decision": "fallback", "result": turn.text})
        self._receipt(turn, step, on_text, fallback=True)
        await self.recorder.end_step(step)
        return turn

    async def _ask_again(
        self, turn: Turn, step: Step, on_host: Callable[[str], None] | None
    ) -> list[dict[str, Any]]:
        """A silent reply: ask once more with the cue, and say so when it happens. A pause
        with no words looks like a hang to the person reading."""
        turn.reasks += 1
        step["host"].append({"decision": "asked again"})
        await self.recorder.end_step(step)
        if on_host:
            # The last call's name, without a suffix such as " (rejected)".
            last = turn.calls[-1].split(" (")[0] if turn.calls else ""
            after = f" after {last}" if last else ""
            on_host(f"the model said nothing{after}; asking again")
        return [CUE]

    def _kept(self, on_text: TextCallback | None) -> TextCallback:
        """Show the customer words, and keep them: the record says what they read."""

        def show(words: str) -> None:
            self.recorder.read += words
            if on_text:
                on_text(words)

        return show

    def _live(self, on_text: TextCallback | None) -> TextCallback | None:
        """The callback that streams the model's words: none while the check holds them."""
        return None if self._gated() else on_text

    def _failed_check(self, request: str, answer: str) -> Check | None:
        """The first check of the hook that the answer fails. With no record, none: the host
        does not know whether the record changed, so it believes nothing."""
        records = self.recorder.turn_records()
        if records is None:
            return None
        events = diff(*records)
        return next((c for c in self.checks if c.fails(request, answer, events)), None)

    def _gated(self) -> bool:
        """Whether the host checks each answer: the check is on and the record can be read."""
        return bool(self.checks) and self.recorder.turn_records() is not None

    async def _answer(
        self,
        text: str,
        turn: Turn,
        step: Step,
        on_text: TextCallback | None,
        on_host: Callable[[str], None] | None,
        retry: bool = True,
    ) -> list[dict[str, Any]]:
        """Run the hook: check an answer against the events of its turn (catch.py), then
        show it.

        The answer is the last message of the history. The first failed check of the turn,
        with a retry allowed: take the answer out of the history and return it with the
        check's correction, the messages of the retry. Otherwise a failed check adds its
        note, in the answer and in the history, so the next turn does not build on it.
        With the checks on, the words reach the customer only here, after the checks.
        """
        turn.text = text
        failed = self._failed_check(turn.request, text)
        if failed and retry and not turn.caught:
            turn.caught = failed.name
            self._keep_facts(text, turn)
            step["host"].append({"decision": f"caught {failed.name}"})
            await self.recorder.end_step(step)
            if on_host:
                on_host(failed.host)
            return [self.messages.pop(), {"role": "user", "content": failed.correction}]
        if failed:
            self._settle(failed, turn, step)
        self._receipt(turn, step, on_text)
        self._show_held(turn, step)
        if self._gated() and on_text:
            on_text(turn.text)
        return []

    def _keep_facts(self, text: str, turn: Turn) -> None:
        """Save the facts of a reply that the customer will not read as it is. Only after a
        read tool ran in this turn: before that, the model has looked nothing up."""
        looked_up = any(c in self.available and c not in self.mutation_tools for c in turn.calls)
        if self.facts and looked_up and self._gated():
            turn.held += [fact for fact in self.facts(text) if fact not in turn.held]

    def _show_held(self, turn: Turn, step: Step) -> None:
        """Put the held facts before the answer, unless it repeats them word for word. For the
        customer only: the history stays as it was."""
        if facts := " ".join(fact for fact in turn.held if fact not in turn.text):
            turn.text = f"{facts}\n\n{turn.text}"
            step["host"].append({"decision": "showed held facts", "result": facts})

    def _settle(self, failed: Check, turn: Turn, step: Step) -> None:
        """A check failed again, with no retry left. A check with a note warns, in the answer
        and in the history; with the receipt on, the receipt tells instead. A check with no
        note leaves the request open."""
        if not failed.note:
            turn.still_open = True
            step["host"].append({"decision": "left open"})
            return
        turn.warned = True
        note = "" if self.receipt else failed.note
        turn.text = self.messages[-1]["content"] = turn.text + note
        step["host"].append({"decision": "warned", "result": note.strip() or "the receipt"})

    def _receipt(
        self, turn: Turn, step: Step, on_text: TextCallback | None, fallback: bool = False
    ) -> None:
        """With the receipt on, end the answer with the shop's receipt: the true change of
        the turn, from the record (catch.shop_receipt). The history keeps it, so the model
        reads it in the next turn. With no record, no receipt: nothing is known."""
        records = self.recorder.turn_records()
        if not self.receipt or records is None:
            return
        line = shop_receipt(diff(*records))
        turn.text += "\n\n" + line
        if fallback:  # the host's answer is not in the history: the receipt goes in alone
            self.messages.append({"role": "assistant", "content": line})
        else:
            self.messages[-1]["content"] = turn.text
        step["host"].append({"decision": "receipt", "result": line})
        if on_text and (fallback or not self._gated()):  # the answer is already shown
            on_text("\n\n" + line)

    def _fallback(self, calls: list[str], reason: str) -> str:
        """The host's own answer when the model gives none. It lists only actions that ran."""
        # A name with a suffix, such as "apply_deal (rejected)", is a call that did not run.
        completed = [name for name in calls if " (" not in name and name in self.mutation_tools]
        return reason + (
            " Completed actions: "
            + ", ".join(completed)
            + ". Changes already made were kept; review the cart or orders before continuing."
            if completed
            else " No business changes were completed this turn."
        )

    def _record_reply(self, reply: Reply, turn: Turn) -> list[tuple[ToolCall, dict[str, Any]]]:
        """Add the model's reply to the history, in the shape that the model API expects.

        Return the tool requests, each with its repaired arguments.
        """
        prepared = []
        for call in reply.tool_calls:
            arguments, coerced = self._normalize_arguments(call.name, call.arguments)
            turn.coercions += len(coerced)
            prepared.append((call, arguments))
        message: dict[str, Any] = {"role": "assistant", "content": reply.text}
        if prepared:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": json.dumps(arguments)},
                }
                for call, arguments in prepared
            ]
        self.messages.append(message)
        return prepared

    def _normalize_arguments(
        self, name: str, arguments: dict[str, Any]
    ) -> tuple[dict[str, Any], list[str]]:
        """Repair simple type slips in replies that reached the host; MCP validates the rest."""
        schema = self.available.get(name, {}).get("function", {}).get("parameters", {})
        properties = schema.get("properties", {})
        normalized = dict(arguments)
        normalized.pop("session_id", None)  # the host adds the session ID in _dispatch
        normalized.pop("customer_said_yes", None)  # and the customer's yes (_yes)
        for key, parameter in properties.items():
            if key not in normalized and "default" in parameter:
                normalized[key] = parameter["default"]
        coerced: list[str] = []
        for key, value in normalized.items():
            expected = properties.get(key, {}).get("type")
            # A number where the schema wants text, for example house number 12.
            # In Python, True and False are also integers; do not change them.
            if (
                expected == "string"
                and isinstance(value, (int, float))
                and (not isinstance(value, bool))
            ):
                normalized[key] = str(value)
                coerced.append(key)
            elif expected == "integer" and isinstance(value, str):
                # Text where the schema wants an integer, for example quantity "2".
                try:
                    normalized[key] = int(value)
                except ValueError:
                    continue  # not a number; the server rejects it with a clear message
                coerced.append(key)
        return (normalized, coerced)

    async def _run_tools(
        self,
        prepared: list[tuple[ToolCall, dict[str, Any]]],
        advertised: set[str],
        turn: Turn,
        completed: dict[str, str],
        dispatched: int,
        on_tool: Callable[[str], None] | None,
        step: Step,
    ) -> int:
        """Run the tool requests of one reply. Return the new count of tool calls.

        Each request gets one tool message, also a request that the host refuses.
        The model API needs an answer for each call ID, and the model can read the
        refusal and correct itself.
        """
        for call, arguments in prepared:
            if on_tool:
                on_tool(call.name)
            # The same tool with the same arguments is the same action.
            fingerprint = json.dumps([call.name, arguments], sort_keys=True)
            decision = "ran"
            # A host argument that the model does not see goes into the record beside the
            # model's arguments, so the record says why an order was placed or refused.
            host = self._host_arguments(call.name, turn.request, completed)
            try:
                if call.name not in advertised:
                    raise ToolError(f"Tool {call.name!r} is not available to this agent.")
                if dispatched >= self.max_tool_calls:
                    turn.exhausted = True
                    raise ToolError(
                        "Tool-call budget reached; no further tools will execute this turn."
                    )
                dispatched += 1
                if call.name in self.mutation_tools and fingerprint in completed:
                    # The model asked for the same business action twice in one turn.
                    # Do not run it again; give the first result back.
                    turn.duplicates += 1
                    decision = "blocked repeat"
                    output = (
                        "Already completed once this turn; not executed again. Use quantity for identical items. Previous result: "
                        + completed[fingerprint]
                    )
                    turn.calls.append(f"{call.name} (duplicate suppressed)")
                else:
                    data = await self._dispatch(call.name, arguments | host, turn.calls)
                    output = json.dumps(data, ensure_ascii=False, default=str)
                    if call.name in self.mutation_tools:
                        completed[fingerprint] = output
            except ToolError as exc:
                decision = "rejected"
                output = f"Rejected: {exc}"
                turn.calls.append(f"{call.name} (rejected)")
            step["host"].append(
                {
                    "tool": call.name,
                    "arguments": arguments,
                    **host,
                    "decision": decision,
                    "result": output,
                }
            )
            self.messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
        return dispatched

    def _host_arguments(self, tool: str, request: str, completed: dict[str, str]) -> dict[str, Any]:
        """The arguments that the host adds and the model does not see, besides the session ID."""
        return (
            {"customer_said_yes": self._yes(request, completed)} if tool in self.yes_tools else {}
        )

    def _yes(self, request: str, completed: dict[str, str]) -> bool:
        """The customer's yes, for a tool that needs it. A yes approves what the customer saw
        before their message: after a business action of this turn, the order is not that
        one any more, so the yes does not hold. Without a consent reader the host vouches."""
        if not self.consent:
            return True
        return not completed and self.consent(request)

    async def _dispatch(self, name: str, arguments: dict[str, Any], calls: list[str]) -> Any:
        """Call one tool on the MCP server, with the host's session ID."""
        if name in self.session_tools:
            arguments = {**arguments, "session_id": self.session_id}
        result = await self.client.call_tool(name, arguments)
        data = result.data
        calls.append(name)
        return data
