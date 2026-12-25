"""The conditions of a run, stamped beside its records: what served the model, and which
code ran. A count can be set beside another only when both say what produced them.

The server is asked, not the settings: a run on another rapid-mlx or on the multimodal path
says so even when nobody meant to change it. A field the server does not report stays None
("not recorded"), as on a hosted model, which is never asked.
"""

import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2 as httpx

from agent_observability.llm.memory import number, read_json, read_local, read_status


async def serving(base_url: str, api_key: str) -> dict[str, Any]:
    """What the local model server says about itself."""
    health = await read_json(base_url, api_key, "/health") or {}
    runtime = await read_json(base_url, api_key, "runtime/config") or {}
    settings = {f.get("field"): f.get("value") for f in runtime.get("fields", [])}
    metrics = await read_local(base_url, api_key, "/metrics")
    # Prometheus build info: rapid_mlx_build_info{version="1.1.0",model="..."} 1
    build = re.search(
        r'rapid_mlx_build_info\{[^}]*version="([^"]+)"', metrics.text if metrics else ""
    )
    status = await read_status(base_url, api_key) or {}
    port = httpx.URL(base_url).port
    return {
        "serving_path": health.get("model_type"),  # "llm": text only; "mllm": multimodal
        "rapid_mlx": build[1] if build else None,
        # A rapid-mlx bump once came with a new Python, unseen (experiments/dependency.md).
        "rapid_mlx_python": server_python(port) if build else None,
        "prefix_cache": settings.get("enable_prefix_cache"),
        "kv_cache_dtype": settings.get("kv_cache_dtype"),
        # After a new download, the same model name can mean other files.
        "weights": weights(health.get("model_name"), port) if build else None,
        # Which runs shared one start of the server, and which did not.
        "server_started": started(number(status.get("uptime_s"))),
    }


def started(uptime: float | None) -> str | None:
    """When the server started, from the seconds it says it has been up."""
    if uptime is None:
        return None
    return (datetime.now().astimezone() - timedelta(seconds=uptime)).isoformat(timespec="seconds")


# make model and make up write the server's Python and the downloaded models here at start,
# and empty both when they stop that server.
RECORDED_PYTHON = Path(".run/model-python")
RECORDED_WEIGHTS = Path(".run/model-weights")


def server_python(port: int | None) -> str | None:
    """The Python of the rapid-mlx server on this port, as "3.12.16", or None.

    The server does not report it, and may run as another user whose home this user cannot
    enter (SECURITY.md 3.6), so the stamp cannot look itself. make model asks rapid-mlx's own
    Python, as the user who runs it, and records it with the server's port in this folder's
    .run/: "3.12.16 9000". A server on another port, or started another way or from another
    folder, leaves it unrecorded."""
    try:
        said = re.fullmatch(r"(\d+\.\d+\.\d+) (\d+)", RECORDED_PYTHON.read_text().strip())
    except OSError:
        return None
    return said[1] if said and said[2] == str(port) else None


def weights(model: str | None, port: int | None) -> str | None:
    """The exact files behind the model's name, such as "mlx-community/gemma-4-e4b-it-4bit@475b908...":
    the name and its revision, a commit of the model's repository on Hugging Face. Or None.

    The server reports only the name. So make model records the revision of every downloaded
    model, as the user who runs rapid-mlx (server_python says why): the port on the first
    line, then a line for each model."""
    try:
        port_line, *models = RECORDED_WEIGHTS.read_text().splitlines()
    except (OSError, ValueError):  # no record, or an emptied one
        return None
    if not model or port_line != str(port):
        return None
    folder = "models--" + model.replace("/", "--")  # its name in the download cache
    revision = dict(line.split() for line in models).get(folder)
    return f"{model}@{revision}" if revision else None


def code(where: Path = Path(__file__).parent) -> dict[str, Any]:
    """The git commit of the code, and whether files had changed since it."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
        if done.returncode:
            raise OSError(done.stderr)
        return done.stdout.strip()

    try:
        return {
            "commit": git("rev-parse", "HEAD"),
            "uncommitted_changes": bool(git("status", "--porcelain")),
        }
    except OSError:  # no git, or not a checkout: a copy of the code says nothing
        return {"commit": None, "uncommitted_changes": None}
