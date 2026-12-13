"""The conditions of a run, stamped beside its records: what served the model, which code
ran, and what the machine ran on. A count can be set beside another only when both say
what produced them.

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


def run(*command: str) -> str | None:
    """The output of a command, or None when it is missing, refused or fails."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def server_python(port: int | None) -> str | None:
    """The Python of the rapid-mlx server on this port, as "3.12.16", or None.

    The server runs as another user, maybe (SECURITY.md 3.6), and does not report its
    Python. So the stamp reads the process list, which shows every user's command line:
    a uv tool runs as <tool folder>/bin/python <...>/rapid-mlx serve ... --port 9000. That
    python is a link into uv's Python store, whose folder names the exact version
    (cpython-3.12.16-macos-aarch64-none). Following links runs nothing of the other user's."""
    for line in (run("ps", "-axww", "-o", "command=") or "").splitlines():
        words = line.split()
        if "serve" in words and str(port) in words and any("rapid-mlx" in w for w in words):
            found = re.search(r"cpython-(\d+\.\d+\.\d+)", str(Path(words[0]).resolve()))
            if found:
                return found[1]
    return None


def machine() -> dict[str, Any]:
    """What the Mac ran on: the power source, from pmset (no password needed)."""
    power = re.search(r"drawing from '([^']+)'", run("pmset", "-g", "batt") or "")
    return {"power": power[1] if power else None}  # "AC Power" or "Battery Power"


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
