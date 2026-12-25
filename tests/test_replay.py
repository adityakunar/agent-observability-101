"""The replay script of the first-order deep-dish, with a stand-in for the model server.

uv run pytest tests/test_replay.py -v
"""

import json
import runpy
import sys
from pathlib import Path

import pytest

from agent_observability.evaluate import texts
from agent_observability.observe import conditions

SCRIPT = Path(__file__).parents[1] / "deep-dish/first-order/replay.py"


def test_a_replay_saves_its_counts_with_the_texts_and_the_stamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def chat(name: str, tool: str) -> str:
        """A recorded chat whose model had one tool, as record.py writes it."""
        lines = [
            {"kind": "session", "tools": [{"function": {"name": tool}}]},
            {"kind": "step", "request": [{"role": "system", "content": "Be kind."}]},
        ]
        (tmp_path / name).write_text("\n".join(map(json.dumps, lines)))
        return name

    async def serving(base_url: str, api_key: str) -> dict[str, str]:
        assert base_url == "http://localhost:9000/v1"
        return {"weights": "gemma@475b908", "server_started": "2026-12-25T20:26:43+01:00"}

    class Reply:
        """The model calls a tool only when it has the menu."""

        def __init__(self, request, timeout):  # type: ignore[no-untyped-def]
            self.calls = [
                t for t in json.loads(request.data)["tools"] if t["function"]["name"] == "menu"
            ]

        def __enter__(self):  # type: ignore[no-untyped-def]
            return self

        def __exit__(self, *_: object) -> None: ...

        def read(self) -> str:
            return json.dumps({"choices": [{"message": {"tool_calls": self.calls}}]})

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(conditions, "serving", serving)
    monkeypatch.setattr("urllib.request.urlopen", Reply)
    old, new = chat("old.jsonl", "menu"), chat("new.jsonl", "cart")
    monkeypatch.setattr(sys, "argv", ["replay.py", old, new, "--times", "3"])
    runpy.run_path(str(SCRIPT), run_name="__main__")

    assert "3 of 3 called a tool (44% to 100%)  old.jsonl" in capsys.readouterr().out
    [saved] = (tmp_path / ".run/replays").glob("*.json")
    found = json.loads(saved.read_text())
    assert found["counts"] == {"old.jsonl": [3, 3], "new.jsonl": [0, 3]}
    assert found["conditions"]["weights"] == "gemma@475b908"
    assert found["conditions"]["server_started"] == ["2026-12-25T20:26:43+01:00"]
    assert (found["conditions"]["temperature"], len(found["conditions"]["commit"])) == (0.2, 40)
    prompt = texts.fingerprint("Be kind.")
    assert found["texts"]["old.jsonl"]["prompt"] == prompt
    assert set(found["texts"]["new.jsonl"]) == {"prompt", "cart"}
