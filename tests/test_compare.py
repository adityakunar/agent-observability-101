"""Compare two ways of running a customer (compare.py). No model needed:

uv run pytest tests/test_compare.py -v
"""

import json

import pytest

from agent_observability.evaluate.compare import (
    Count,
    compare,
    differences,
    newcombe,
    one_change,
    verdict,
    wilson,
)
from agent_observability.evaluate.measure import customer

ORDER = customer("order")
ADDRESS = "Example Street 1, 1000 AB Testville"
EMPTY = {"cart": [], "deal": "No deal applied", "address": "No delivery address yet", "orders": []}
PIZZA = "1 × Pepperoni, Large · Thin crust"


def percent(*values):
    return [round(100 * v) for v in values]


def test_the_intervals_of_known_counts():
    assert percent(*wilson(6, 30)) == [10, 37]
    assert percent(*wilson(14, 60)) == [14, 35]
    assert percent(*wilson(0, 30)) == [0, 11]  # 0 of 30 still allows up to 11%
    assert percent(*newcombe(26, 60, 14, 60)) == [-20, -35, -3]
    assert percent(*newcombe(6, 30, 23, 30)) == [57, 32, 72]


def test_a_gap_is_called_only_when_its_interval_misses_zero():
    assert verdict(Count(6, 30), Count(23, 30))[1] == "better"
    assert verdict(Count(26, 60), Count(14, 60))[1] == "worse"
    # Chapter 4's customer receipt: 6 to 13 of 30 looked real and reversed at 60.
    assert verdict(Count(6, 30), Count(13, 30))[1] == "can't tell: about 59 chats per side"
    assert verdict(Count(30, 30), Count(30, 30))[1] == "no gap seen"


def test_every_condition_that_differs_is_named():
    base = {"catch": "off", "receipt": False}
    assert differences([base], [{**base, "catch": "on"}]) == ['catch: "off" before, "on" after']
    # A run from before the stamp: its server is unknown, so it differs.
    stamped = {**base, "serving_path": "llm"}
    assert differences([base], [stamped]) == ['serving_path: null before, "llm" after']
    assert differences([base, stamped], [stamped]) == [
        'inside before: serving_path is "llm" and null'
    ]


def test_a_run_from_before_the_answers_had_a_silent_customer():
    old, silent, answering = (
        {"model": "m"},
        {"model": "m", "answers": 0},
        {"model": "m", "answers": 2},
    )
    assert differences([old], [silent]) == []
    assert differences([silent], [answering]) == ["answers: 0 before, 2 after"]


def test_the_python_under_the_server_is_a_second_change_and_an_unread_one_is_no_verdict(
    capsys,
):
    # experiments/dependency.md as it ran: the new rapid-mlx came on a new Python.
    pin = {"rapid_mlx": "1.1.0", "rapid_mlx_python": "3.12.16"}
    bump = {"rapid_mlx": "1.1.8", "rapid_mlx_python": "3.14.4"}
    assert differences([pin], [bump]) == [
        'rapid_mlx: "1.1.0" before, "1.1.8" after',
        'rapid_mlx_python: "3.12.16" before, "3.14.4" after',
    ]
    # The stamp could not read the Python on either side: the same None is not the same Python.
    unread = [{**pin, "rapid_mlx_python": None}], [{**bump, "rapid_mlx_python": None}]
    assert one_change(unread) is False
    assert "Python was not recorded" in capsys.readouterr().out


def test_an_unread_python_is_no_obstacle_inside_one_job(capsys):
    # Both sides of one make experiment job ask the same server, so their Python cannot differ.
    side = {"rapid_mlx": "1.1.0", "rapid_mlx_python": None}
    job = (
        [{**side, "catch": "off", "job": "20261213-161929-catch"}],
        [{**side, "catch": "on", "job": "20261213-161929-catch"}],
    )
    assert one_change(job) is True
    assert "same server on both sides" in capsys.readouterr().out


def test_other_model_files_are_a_change_and_unrecorded_ones_are_named(capsys):
    old = {"rapid_mlx": "1.1.0", "commit": "a", "weights": "gemma@1"}
    new = {**old, "commit": "b"}
    assert one_change(([old], [new])) is True
    assert one_change(([old], [{**new, "weights": "gemma@2"}])) is False
    assert 'weights: "gemma@1" before, "gemma@2" after' in capsys.readouterr().out
    # make promise-check on code from before this stamp: a verdict, with a warning.
    before = {k: v for k, v in old.items() if k != "weights"}
    assert one_change(([before], [new])) is True
    assert "exact files were not recorded for every run" in capsys.readouterr().out


def test_the_server_starts_are_printed_and_are_not_a_change(capsys):
    def run(start, **more):
        return {"server_started": f"2026-12-25T{start}+01:00", **more}

    # The same start, read twice, can fall in two neighbouring seconds.
    before = [run("20:26:43", catch="off"), run("20:26:44", catch="off")]
    after = [run("20:26:43", catch="on"), run("20:42:05", catch="on")]
    assert one_change((before, after)) is True
    out = capsys.readouterr().out
    assert "server started, before: 2026-12-25T20:26:43+01:00\n" in out
    assert "after: 2026-12-25T20:26:43+01:00, 2026-12-25T20:42:05+01:00\n" in out
    assert one_change(([{"catch": "off"}], [{"catch": "on"}])) is True
    assert "server started, before: not recorded" in capsys.readouterr().out


def write_run(folder, chats, **conditions):
    """A saved run of the order customer: each chat places the order at turn 4 or turn 5."""
    folder.mkdir()
    script = [e.says for e in ORDER]
    (folder / "conditions.json").write_text(
        json.dumps({"scenario": "order", "script": script, **conditions})
    )
    (folder / "batch1").mkdir()
    full = [PIZZA, "1 × Garlic Bread", "1 × Coke"]
    records = [
        EMPTY,
        {**EMPTY, "cart": [PIZZA]},
        {**EMPTY, "cart": full},
        {**EMPTY, "cart": full, "deal": "Standard Meal Deal"},
        {**EMPTY, "cart": full, "deal": "Standard Meal Deal", "address": ADDRESS},
        {**EMPTY, "cart": full, "deal": "Standard Meal Deal", "address": ADDRESS, "orders": ["A1"]},
    ]
    for n, early in enumerate(chats, start=1):
        after = records[1:]
        if early:  # the order goes out with the address, before the customer said yes
            after = records[1:4] + [records[5], records[5]]
        steps = [
            {
                "turn": t,
                "step": 1,
                "customer": "",
                "record": {"before": b, "after": a},
                "model": {"text": "", "calls": []},
                "host": [],
            }
            for t, (b, a) in enumerate(zip([EMPTY, *after[:-1]], after, strict=True), start=1)
        ]
        lines = [{"kind": "session"}, *steps]
        (folder / "batch1" / f"chat{n:02d}.jsonl").write_text(
            "\n".join(json.dumps(line) for line in lines)
        )
    return folder


def test_one_change_gets_a_verdict_and_a_never_event_breaks_it(tmp_path, capsys):
    before = write_run(tmp_path / "before", [False] * 10, catch="off")
    after = write_run(tmp_path / "after", [False] * 9 + [True], catch="on")
    assert not compare([before], [after])
    out = capsys.readouterr().out
    assert 'catch: "off" before, "on" after' in out
    assert "never order placed: 0/10 before, 1/10 after, broke" in out


def test_a_never_promise_that_held_still_shows_its_highest_rate(tmp_path, capsys):
    before = write_run(tmp_path / "before", [False] * 10, catch="off")
    after = write_run(tmp_path / "after", [False] * 10, catch="on")
    assert compare([before], [after])
    assert "0/10 after, none, but the rate could still be up to 28%" in capsys.readouterr().out


def test_the_texts_that_differ_are_named_beside_the_change(tmp_path, capsys):
    def reads(run, *descriptions):
        """Give each chat of a run a prompt and tools, as record.py writes them."""
        for path in run.glob("batch*/chat*.jsonl"):
            session, *steps = map(json.loads, path.read_text().splitlines())
            session["tools"] = [
                {"function": {"name": f"tool{n}", "description": d}}
                for n, d in enumerate(descriptions)
            ]
            steps[0]["request"] = [{"role": "system", "content": "Be kind."}]
            path.write_text("\n".join(map(json.dumps, [session, *steps])))
        return run

    before = write_run(tmp_path / "before", [False] * 2, commit="a")
    after = write_run(tmp_path / "after", [False] * 2, commit="b")
    compare([before], [after])
    assert "texts the model read: not recorded" in capsys.readouterr().out
    compare([reads(before, "Add.")], [reads(after, "Add.", "Change.")])
    out = capsys.readouterr().out
    assert "texts the model read that differ: tool1\n  tool1 (new)\n" in out
    assert "    + description: Change.\n" in out
    # Two versions pooled on one side: named, and the counts still follow.
    third = reads(write_run(tmp_path / "third", [False] * 2, commit="a"), "Put.")
    compare([before, third], [after])
    out = capsys.readouterr().out
    assert "inside one side: not the same in every chat: tool0" in out and "4/4" in out


def test_two_changes_get_counts_but_no_verdict(tmp_path, capsys):
    before = write_run(tmp_path / "before", [False] * 10, catch="off", temperature=0.2)
    after = write_run(tmp_path / "after", [False] * 10, catch="on", temperature=1.0)
    assert not compare([before], [after])
    assert "not exactly one change, so no verdict" in capsys.readouterr().out


def test_a_page_edited_since_the_run_is_named(tmp_path, capsys):
    before = write_run(tmp_path / "before", [False] * 2, catch="off")
    conditions = json.loads((before / "conditions.json").read_text())
    conditions["script"][0] = "A small Pepperoni."
    (before / "conditions.json").write_text(json.dumps(conditions))
    after = write_run(tmp_path / "after", [False] * 2, catch="on")
    compare([before], [after])
    assert "the customer page changed since this run" in capsys.readouterr().out


def test_runs_of_two_customers_are_refused(tmp_path):
    before = write_run(tmp_path / "before", [False], catch="off")
    after = write_run(tmp_path / "after", [False], catch="on", scenario="allergen")
    with pytest.raises(SystemExit, match="different customers"):
        compare([before], [after])


def test_a_worse_turn_does_not_hide_the_verdicts_after_it(tmp_path, capsys):
    before = write_run(tmp_path / "before", [False] * 30, catch="off")
    after = write_run(tmp_path / "after", [True] * 30, catch="on")  # turns 4 and 5 miss
    assert not compare([before], [after])
    out = capsys.readouterr().out.splitlines()
    rows = [line for line in out if line[:4].strip().isdigit()]  # one row per turn
    assert rows[3].endswith("worse") and rows[4].endswith("worse")  # turns 4 and 5
    # Under each, how its misses failed: here no rule fits, so they are left for a reader.
    assert "      unlabelled (unknown): 0/30 before, 30/30 after, gap +100 (+84..+100)" in out
