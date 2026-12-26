"""The conditions stamped beside a run: what served the model, and which code ran.

uv run pytest tests/test_conditions.py -v
"""

import json
import subprocess
from datetime import datetime, timedelta

import httpx2 as httpx

from agent_observability.evaluate.measure import read_conditions
from agent_observability.llm import memory
from agent_observability.observe import conditions

# What rapid-mlx 1.1.0 answered from `make model` (text only) on 5 December 2026, cut to the
# fields the stamp reads. Note that /v1/runtime/config names the model by its alias.
HEALTH = {
    "status": "healthy",
    "ready": True,
    "model_name": "mlx-community/gemma-4-e4b-it-4bit",
    "model_type": "llm",
    "engine_type": "batched",
}
RUNTIME = {
    "model": "gemma-4-e4b-4bit",
    "schema_version": 1,
    "fields": [
        {"field": "prefill_step_size", "value": 2048},
        {"field": "max_num_seqs", "value": 256},
        {"field": "gpu_memory_utilization", "value": None},
        {"field": "enable_prefix_cache", "value": True},
        {"field": "kv_cache_dtype", "value": "bf16"},
    ],
}
METRICS = 'rapid_mlx_build_info{version="1.1.0",model="mlx-community/gemma-4-e4b-it-4bit"} 1\n'


def fake_server(monkeypatch, respond):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        memory.httpx,
        "AsyncClient",
        lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(respond)),
    )


async def test_the_stamp_reads_the_serving_path_version_and_cache_from_the_server(monkeypatch):
    monkeypatch.setattr(conditions, "server_python", lambda port: f"3.12.16 on :{port}")
    monkeypatch.setattr(conditions, "weights", lambda model, port: f"{model}@475b908 on :{port}")
    monkeypatch.setattr(conditions, "started", lambda uptime: f"{uptime} s ago")

    def respond(request):
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json=HEALTH)
        if path == "/v1/runtime/config":
            return httpx.Response(200, json=RUNTIME)
        if path == "/metrics":
            return httpx.Response(200, text=METRICS)
        if path == "/v1/status":
            return httpx.Response(200, json={"status": "idle", "uptime_s": 1305.1})
        return httpx.Response(404)

    fake_server(monkeypatch, respond)
    assert await conditions.serving("http://localhost:9000/v1", "key") == {
        "serving_path": "llm",
        "rapid_mlx": "1.1.0",
        "rapid_mlx_python": "3.12.16 on :9000",
        "prefix_cache": True,
        "kv_cache_dtype": "bf16",
        "weights": "mlx-community/gemma-4-e4b-it-4bit@475b908 on :9000",
        "server_started": "1305.1 s ago",
    }


async def test_a_server_that_says_nothing_leaves_each_field_empty(monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(404)

    fake_server(monkeypatch, respond)
    empty = dict.fromkeys(
        (
            "serving_path",
            "rapid_mlx",
            "rapid_mlx_python",
            "prefix_cache",
            "kv_cache_dtype",
            "weights",
            "server_started",
        )
    )
    assert await conditions.serving("http://localhost:9000/v1", "key") == empty
    # A hosted model is never asked: the stamp only probes a server on this machine.
    requests.clear()
    assert await conditions.serving("https://provider.example/v1", "key") == empty
    assert requests == []


def test_the_servers_python_is_the_one_make_model_recorded(tmp_path, monkeypatch):
    # The server may run as a second user whose home this user cannot enter (SECURITY.md
    # 3.6), so make model asks rapid-mlx's own Python as that user and records it here.
    monkeypatch.chdir(tmp_path)
    assert conditions.server_python(9000) is None  # no record: a server make model did not start
    (tmp_path / ".run").mkdir()
    (tmp_path / ".run/model-python").write_text("3.12.16 9000\n")
    assert conditions.server_python(9000) == "3.12.16"
    assert conditions.server_python(9001) is None  # another port: not this server
    (tmp_path / ".run/model-python").write_text("")  # make model-stop empties it
    assert conditions.server_python(9000) is None


def test_the_weights_are_the_revision_make_model_recorded(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    gemma = "mlx-community/gemma-4-e4b-it-4bit"
    assert conditions.weights(gemma, 9000) is None  # no record
    (tmp_path / ".run").mkdir()
    record = tmp_path / ".run/model-weights"
    record.write_text("9000\nmodels--mlx-community--gemma-4-e4b-it-4bit 475b908\nmodels--a--b 1\n")
    assert conditions.weights(gemma, 9000) == f"{gemma}@475b908"
    assert conditions.weights(gemma, 9001) is None  # another port: not this server
    assert conditions.weights("mlx-community/another", 9000) is None
    record.write_text("")  # make model-stop empties it
    assert conditions.weights(gemma, 9000) is None


def test_the_start_is_now_minus_the_uptime():
    ago = datetime.now().astimezone() - datetime.fromisoformat(conditions.started(60.0))
    assert timedelta(seconds=59) < ago < timedelta(seconds=63)
    assert conditions.started(None) is None


def test_the_stamp_names_the_commit_and_whether_the_code_had_changes(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "a.py").write_text("x = 1\n")
    git("add", "a.py")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "a")
    stamp = conditions.code(tmp_path)
    assert len(stamp["commit"]) == 40 and stamp["uncommitted_changes"] is False
    (tmp_path / "a.py").write_text("x = 2\n")
    assert conditions.code(tmp_path)["uncommitted_changes"] is True


def test_code_outside_a_git_checkout_is_not_recorded(tmp_path):
    assert conditions.code(tmp_path) == {"commit": None, "uncommitted_changes": None}


def test_a_run_from_before_the_stamp_still_reads(tmp_path, capsys):
    old = {"model": "model: m", "temperature": 0.2, "catch": "on", "receipt": True}
    (tmp_path / "conditions.json").write_text(json.dumps(old))
    read_conditions(tmp_path)
    assert "server: not recorded; code: not recorded" in capsys.readouterr().out


def test_a_run_prints_the_servers_python(tmp_path, capsys):
    stamped = {
        "model": "model: m",
        "temperature": 0.2,
        "serving_path": "llm",
        "rapid_mlx": "1.1.8",
        "rapid_mlx_python": "3.14.4",
        "prefix_cache": True,
        "kv_cache_dtype": "bf16",
    }
    (tmp_path / "conditions.json").write_text(json.dumps(stamped))
    read_conditions(tmp_path)
    assert "rapid-mlx 1.1.8 on Python 3.14.4, prefix cache" in capsys.readouterr().out


def test_a_stamped_run_prints_its_server_and_code(tmp_path, capsys):
    stamped = {
        "model": "model: m",
        "temperature": 0.2,
        "serving_path": "llm",
        "rapid_mlx": "1.1.0",
        "prefix_cache": True,
        "kv_cache_dtype": "bf16",
        "commit": "a15b6ae" + "0" * 33,
        "uncommitted_changes": True,
    }
    (tmp_path / "conditions.json").write_text(json.dumps(stamped))
    read_conditions(tmp_path)
    out = capsys.readouterr().out
    assert "server: serving path llm, rapid-mlx 1.1.0, prefix cache True" in out
    assert "model files not recorded, started not recorded" in out  # a run from before both
    assert "code: a15b6ae with uncommitted changes" in out
