"""The conditions of a run, stamped beside its records: what served the model, and which
code ran. A count can be set beside another only when both say what produced them.

The server is asked, not the settings: a run on another rapid-mlx or on the multimodal path
says so even when nobody meant to change it. A field the server does not report stays None
("not recorded"), as on a hosted model, which is never asked.
"""

import re
import subprocess
from pathlib import Path
from typing import Any

import httpx2 as httpx

from agent_observability.llm.memory import read_json, read_local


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
    return {
        "serving_path": health.get("model_type"),  # "llm": text only; "mllm": multimodal
        "rapid_mlx": build[1] if build else None,
        # A rapid-mlx bump once came with a new Python, unseen (experiments/dependency.md).
        "rapid_mlx_python": server_python(httpx.URL(base_url).port) if build else None,
        "prefix_cache": settings.get("enable_prefix_cache"),
        "kv_cache_dtype": settings.get("kv_cache_dtype"),
    }


# make model and make up write the server's Python here at start, and empty it when they
# stop that server.
RECORDED_PYTHON = Path(".run/model-python")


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
