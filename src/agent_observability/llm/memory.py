"""Read rapid-mlx's own endpoints from a local server: MLX memory and serving rates
(/v1/status), and what the server says about itself (conditions.py)."""

import math
from typing import Any

import httpx2 as httpx
from openai import AsyncOpenAI

from agent_observability.settings.netpolicy import LOOPBACK


async def read_local(base_url: str, api_key: str, path: str) -> httpx.Response | None:
    """GET path, relative to base_url ("status") or to the server's root ("/health")."""
    # Optional extension: never probe remote providers or follow redirects.
    root = httpx.URL(base_url.rstrip("/") + "/")
    if root.host not in LOOPBACK:
        return None
    try:
        async with httpx.AsyncClient(timeout=0.5, follow_redirects=False, trust_env=False) as local:
            response = await local.get(
                str(root.join(path)), headers={"Authorization": f"Bearer {api_key}"}
            )
            response.raise_for_status()
    except httpx.HTTPError:
        return None  # A missing endpoint must not prevent a conversation.
    return response


async def read_json(base_url: str, api_key: str, path: str) -> dict[str, Any] | None:
    response = await read_local(base_url, api_key, path)
    try:
        body = response.json() if response else None
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


async def read_status(base_url: str, api_key: str) -> dict[str, Any] | None:
    return await read_json(base_url, api_key, "status")


def number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value) if value >= 0 else None
    return None


async def read_mlx_peak(client: AsyncOpenAI) -> float | None:
    body = await read_status(str(client.base_url), client.api_key)
    metal = body.get("metal") if body else None
    return number(metal.get("peak_memory_gb")) if isinstance(metal, dict) else None
