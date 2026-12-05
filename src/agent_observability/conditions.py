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
        "prefix_cache": settings.get("enable_prefix_cache"),
        "kv_cache_dtype": settings.get("kv_cache_dtype"),
    }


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
