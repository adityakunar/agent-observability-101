"""The conditions stamped beside a run: what served the model, and which code ran.

uv run pytest tests/test_conditions.py -v
"""

import json
import subprocess

import httpx2 as httpx

from agent_observability import conditions
from agent_observability.llm import memory
from agent_observability.measure import read_conditions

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

    def respond(request):
        path = request.url.path
        if path == "/health":
            return httpx.Response(200, json=HEALTH)
        if path == "/v1/runtime/config":
            return httpx.Response(200, json=RUNTIME)
        if path == "/metrics":
            return httpx.Response(200, text=METRICS)
        return httpx.Response(404)

    fake_server(monkeypatch, respond)
    assert await conditions.serving("http://localhost:9000/v1", "key") == {
        "serving_path": "llm",
        "rapid_mlx": "1.1.0",
        "rapid_mlx_python": "3.12.16 on :9000",
        "prefix_cache": True,
        "kv_cache_dtype": "bf16",
    }


async def test_a_server_that_says_nothing_leaves_each_field_empty(monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(404)

    fake_server(monkeypatch, respond)
    empty = dict.fromkeys(
        ("serving_path", "rapid_mlx", "rapid_mlx_python", "prefix_cache", "kv_cache_dtype")
    )
    assert await conditions.serving("http://localhost:9000/v1", "key") == empty
    # A hosted model is never asked: the stamp only probes a server on this machine.
    requests.clear()
    assert await conditions.serving("https://provider.example/v1", "key") == empty
    assert requests == []


def test_the_servers_python_comes_from_its_process_and_the_link_it_runs(tmp_path, monkeypatch):
    # The process list as ps showed it on 13 December 2026, with the server run as a
    # second user through sudo. The tool folder and uv's Python store are stand-ins, linked
    # as uv links them: the tool's python, a minor-version link, the exact version's folder.
    store = tmp_path / "python"
    real = store / "cpython-3.12.16-macos-aarch64-none" / "bin" / "python3.12"
    real.parent.mkdir(parents=True)
    real.touch()
    (store / "cpython-3.12-macos-aarch64-none").symlink_to(real.parents[1])
    tool = tmp_path / "tools" / "rapid-mlx"
    (tool / "bin").mkdir(parents=True)
    (tool / "bin" / "python").symlink_to(store / "cpython-3.12-macos-aarch64-none/bin/python3.12")
    listing = (
        "sudo -iu ai-playground -- env DO_NOT_TRACK=1 sandbox-exec -p (version 1) rapid-mlx"
        " serve gemma-4-e4b-4bit --host 127.0.0.1 --port 9000 --text-only\n"
        f"{tool}/bin/python /Users/ai-playground/.local/bin/rapid-mlx serve gemma-4-e4b-4bit"
        " --host 127.0.0.1 --port 9000 --text-only\n"
    )
    monkeypatch.setattr(conditions, "run", lambda *command: listing)
    assert conditions.server_python(9000) == "3.12.16"
    assert conditions.server_python(9001) is None  # another port: not this server
    monkeypatch.setattr(conditions, "run", lambda *command: None)  # ps refused (a sandbox)
    assert conditions.server_python(9000) is None


def test_the_machine_stamp_names_the_power_source(monkeypatch):
    battery = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t88%; discharging\n"
    monkeypatch.setattr(conditions, "run", lambda *command: battery)
    assert conditions.machine() == {"power": "Battery Power"}
    monkeypatch.setattr(conditions, "run", lambda *command: None)  # no pmset: not a Mac
    assert conditions.machine() == {"power": None}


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


def test_a_run_prints_the_servers_python_and_the_machine(tmp_path, capsys):
    stamped = {
        "model": "model: m",
        "temperature": 0.2,
        "serving_path": "llm",
        "rapid_mlx": "1.1.8",
        "rapid_mlx_python": "3.14.4",
        "prefix_cache": True,
        "kv_cache_dtype": "bf16",
        "power": "AC Power",
    }
    (tmp_path / "conditions.json").write_text(json.dumps(stamped))
    read_conditions(tmp_path)
    out = capsys.readouterr().out
    assert "rapid-mlx 1.1.8 on Python 3.14.4, prefix cache" in out
    assert "machine: AC Power" in out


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
    assert "code: a15b6ae with uncommitted changes" in out
