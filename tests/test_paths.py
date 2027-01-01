"""The paths of a turn through many saved chats (paths.py). No model needed:

uv run pytest tests/test_paths.py -v
"""

import json

from agent_observability.evaluate.measure import customer
from agent_observability.evaluate.paths import main, path, tree

EMPTY = {"cart": [], "deal": "No deal applied", "address": "No delivery address yet", "orders": []}
BBQ = {**EMPTY, "cart": ["1 × BBQ Chicken, Personal · Thin crust"]}
SWAPPED = {**EMPTY, "cart": ["1 × Margherita, Personal · Thin crust"]}
READ = {"tool": "faq_read", "decision": "ran"}
SWAP = {"tool": "change_pizza", "decision": "ran"}
CLAIM = "I have removed the BBQ Chicken and added a Margherita. Is this correct?"


def step(text="", host=(), before=BBQ, after=BBQ, turn=2):
    calls = [{"tool": act["tool"], "arguments": {}} for act in host if "tool" in act]
    return {
        "kind": "step",
        "turn": turn,
        "step": 1,
        "customer": "swap it",
        "model": {"text": text, "calls": calls},
        "host": list(host),
        "record": {"before": before, "after": after},
    }


def test_a_done_turn_ends_at_its_last_change():
    steps = [
        step(host=[READ]),
        step("It has celery.", host=[SWAP], after=SWAPPED),
        step(host=[{"decision": "asked again"}], before=SWAPPED, after=SWAPPED),
        step("Anything else?", before=SWAPPED, after=SWAPPED),
    ]
    assert path(steps, "done") == ("faq_read", "change_pizza", "done")


def test_a_missed_turn_shows_what_the_bot_said_and_what_the_host_did():
    steps = [
        step(host=[READ]),
        step(CLAIM, host=[{"decision": "caught claim"}]),
        step(host=[{"tool": "change_pizza", "decision": "rejected"}]),
        step("Shall I proceed?"),
    ]
    assert path(steps, "missed") == (
        "faq_read",
        "says it is done, nothing changed",
        "host: caught claim",
        "host: rejected change_pizza",
        "asks",
        "missed",
    )


def test_half_a_change_is_not_called_a_claim_with_nothing_changed():
    steps = [step(host=[SWAP], after=EMPTY), step(CLAIM, before=EMPTY, after=EMPTY)]
    assert path(steps, "missed") == ("change_pizza", "says", "missed")


def test_the_tree_counts_each_branch_and_names_one_chat_at_its_end():
    chats = [
        (("faq_read", "change_pizza", "done"), "batch1/chat01"),
        (("faq_read", "asks", "missed"), "batch1/chat02"),
        (("faq_read", "change_pizza", "done"), "batch1/chat03"),
    ]
    assert tree(chats) == [
        "  3  faq_read",
        "  2    change_pizza",
        "  2      done  (batch1/chat01)",
        "  1    asks",
        "  1      missed  (batch1/chat02)",
    ]


def test_a_saved_run_prints_the_paths_of_one_turn(tmp_path, monkeypatch, capsys):
    script = [e.says for e in customer("allergen")]
    conditions = {"model": "m", "temperature": 0.2, "scenario": "allergen", "script": script}
    (tmp_path / "conditions.json").write_text(json.dumps(conditions))
    (tmp_path / "batch1").mkdir()
    first = step(before=EMPTY, after=BBQ, turn=1)
    chats = {
        "chat01": [first, step(host=[READ]), step(host=[SWAP], after=SWAPPED)],
        "chat02": [first, step(host=[READ]), step(CLAIM)],
        "chat03": [step(before=EMPTY, after=EMPTY, turn=1), step(before=EMPTY, after=EMPTY)],
    }
    for name, steps in chats.items():
        lines = [{"kind": "session", "session_id": "s"}, *steps]
        (tmp_path / "batch1" / f"{name}.jsonl").write_text("\n".join(map(json.dumps, lines)))
    monkeypatch.setattr("sys.argv", ["paths", str(tmp_path), "2"])
    main()
    printed = capsys.readouterr().out
    assert "2 chats where it was possible, 1 done; 1 where it was not" in printed
    assert f"  1      done  ({tmp_path.name}/batch1/chat01)" in printed
    assert f"  1      missed  ({tmp_path.name}/batch1/chat02)" in printed
