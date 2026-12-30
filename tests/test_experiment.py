"""make experiment (experiment.py): one change, both sides in one job. No model needed:

uv run pytest tests/test_experiment.py -v
"""

import json

import pytest

from agent_observability.evaluate import experiment
from agent_observability.evaluate.experiment import ORDER, page, report, result, run_job

PAGE = """
question = "Does the check help?"
customers = ["allergen"]
[before]
catch = "off"
temperature = 0.2
"""


def write(tmp_path, text):
    path = tmp_path / "page.toml"
    path.write_text(text)
    return path


@pytest.mark.parametrize("switch", ["catch", "consent"])
def test_each_example_page_changes_one_switch(switch):
    before, after = page(experiment.Path(f"experiments/{switch}.toml"))["sides"]
    assert (before[switch], after[switch]) == ("off", "on")
    assert {k for k in before if before[k] != after[k]} == {switch}


def test_the_temperature_page_changes_only_the_temperature():
    before, after = page(experiment.Path("experiments/temperature.toml"))["sides"]
    assert (before["temperature"], after["temperature"]) == (1.0, 0.2)
    assert {k for k in before if before[k] != after[k]} == {"temperature"}


@pytest.mark.parametrize(
    ("after", "problem"),
    [
        ("", "exactly one switch, not 0"),
        ('[after]\ncatch = "on"\nconsent = "on"', "exactly one switch, not 2"),
        ('[after]\ncatch = "off"', "exactly one switch, not 0"),  # the same value: no change
        ("[after]\ntemprature = 1.0", "unknown switch temprature"),
        ('[after]\ncatch = "yes"', "CATCH is on, claim, note or off"),
        ('[after]\ncatch = "on"\n[expected]\nserving_path = "llm"', "unknown key expected"),
        ('[after]\ntemperature = "0.2"', "temperature is a number from 0 to 2"),
        ("[after]\ntemperature = 5.0", "temperature is a number from 0 to 2"),
    ],
)
def test_a_page_that_is_not_one_change_is_refused(tmp_path, after, problem):
    with pytest.raises(SystemExit, match=problem):
        page(write(tmp_path, PAGE + after))


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ('chats = "ten"\n' + PAGE, "chats is a whole number"),
        ("chats = 0\n" + PAGE, "chats is a whole number"),
        (PAGE.replace('["allergen"]', '["allergen", "allergen"]'), "list of different customer"),
        (PAGE.replace('["allergen"]', '"allergen"'), "list of different customer"),
        ('before = "x"\nquestion = "?"\n[after]\ncatch = "off"', r"\[before\] is a table"),
    ],
)
def test_values_of_the_wrong_kind_are_refused_before_the_model(tmp_path, text, problem):
    with pytest.raises(SystemExit, match=problem):
        page(write(tmp_path, text))


def test_a_profile_without_temperature_runs_without_one(tmp_path, monkeypatch):
    monkeypatch.setattr(experiment.settings, "llm_temperature", None)
    sides = page(write(tmp_path, PAGE.replace("temperature = 0.2", "") + '[after]\ncatch = "on"'))[
        "sides"
    ]
    assert sides[0]["temperature"] is sides[1]["temperature"] is None


def test_a_page_needs_a_question_and_known_customers(tmp_path):
    with pytest.raises(SystemExit, match="missing question"):
        page(write(tmp_path, '[after]\ncatch = "off"'))
    with pytest.raises(SystemExit, match="nobody"):
        page(write(tmp_path, PAGE.replace("allergen", "nobody") + '[after]\ncatch = "on"'))


async def test_the_sides_interleave_in_one_job_and_are_compared(tmp_path, monkeypatch, capsys):
    calls = []

    async def no_stamp(expect):
        pass

    async def fake_record(
        folder, name, chats, catch, host, temperature, consent, batches, most, job
    ):
        calls.append((folder.name, catch, batches))
        # The record a run leaves: its conditions, and a chat that did the swap or did not.
        folder.mkdir(parents=True)
        conditions = {"scenario": name, "catch": catch, "temperature": temperature, **job}
        conditions["server_started"] = "2026-12-25T20:26:43+01:00"
        (folder / "conditions.json").write_text(json.dumps(conditions))
        (folder / "batch1").mkdir()
        cart = ["1 × Margherita, Personal · Thin crust"] if catch == "on" else []
        bbq = ["1 × BBQ Chicken, Personal · Thin crust"]
        steps = [
            {
                "turn": 1,
                "record": {"before": record(), "after": record(bbq)},
                "customer": "",
                "model": {"text": "", "calls": []},
                "host": [],
            },
            {
                "turn": 2,
                "record": {"before": record(bbq), "after": record(cart)},
                "customer": "",
                "model": {"text": "", "calls": []},
                "host": [],
            },
        ]
        for n in range(chats):
            lines = [{"kind": "session"}, *steps]
            (folder / "batch1" / f"chat{n:02d}.jsonl").write_text("\n".join(map(json.dumps, lines)))

    def record(cart=()):
        return {"cart": list(cart), "deal": "", "address": "", "orders": []}

    monkeypatch.setattr(experiment, "check_stamp", no_stamp)
    monkeypatch.setattr(experiment, "record", fake_record)
    job = tmp_path / "job"
    await run_job(job, page(write(tmp_path, PAGE + '[after]\ncatch = "on"')))
    assert [c[0] for c in calls] == [f"{n}-{side}" for n, side in enumerate(ORDER, start=1)]
    assert [c[1] for c in calls] == ["on" if side == "after" else "off" for side in ORDER]
    assert {c[2] for c in calls} == {1}
    assert report(job)  # one change, the swap went from 0 to 30 of 30
    out = capsys.readouterr().out
    assert 'catch: "off" before, "on" after' in out and "not one job" not in out
    assert "0/30 (0-11%)    30/30 (89-100%)" in out
    # The job's counts, stored once: both sides of each turn, and what every batch shares.
    found = result(job)
    assert found["allergen"]["before"]["turns"][1] == {
        "done": 0,
        "possible": 30,
        "missed": {"unlabelled": 30},
        "requests": 30,  # one model request a turn in these chats
        "seconds": 0,  # they carry no clock
    }
    after = found["allergen"]["after"]
    assert after["turns"][1] == {"done": 30, "possible": 30, "requests": 30, "seconds": 0}
    assert (after["chats"], after["whole"], found["allergen"]["before"]["whole"]) == (30, 30, 0)
    assert after["claims"] == {"caught": 0, "warned": 0, "unseen": 0, "replaced": 0}
    assert after["asks"] == {"caught": 0, "open": 0}
    assert found["conditions"] == {
        "scenario": "allergen",
        "temperature": 0.2,
        "server_started": ["2026-12-25T20:26:43+01:00"],
    }
    assert (found["job"], found["date"]) == ("job", None)
    assert found["texts"] is None  # these chats recorded no prompt and no tools
    # A saved job is compared again without the model, and its counts are saved beside it.
    monkeypatch.setattr(experiment.sys, "argv", ["experiment", str(job)])
    with pytest.raises(SystemExit) as stop:
        experiment.main()
    assert stop.value.code == 0
    assert json.loads((job / "result.json").read_text()) == found


def test_a_page_without_customers_runs_the_tidy_pages_only(tmp_path):
    names = page(
        write(tmp_path, PAGE.replace('customers = ["allergen"]', "") + '[after]\ncatch = "on"')
    )["customers"]
    assert names == ["allergen", "approve", "change", "order", "readme", "total"]
