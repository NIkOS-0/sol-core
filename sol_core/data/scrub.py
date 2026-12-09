"""Remove API keys from recorded payloads before they are written to disk."""

from __future__ import annotations

from typing import Any

SECRET_KEYS = frozenset({"x-cg-pro-api-key", "x_cg_pro_api_key", "x-cg-demo-api-key", "api_key", "authorization"})


def scrub(obj: Any, secrets: list[str]) -> Any:
    if isinstance(obj, dict):
        return {k: ("***" if str(k).lower() in SECRET_KEYS else scrub(v, secrets)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v, secrets) for v in obj]
    if isinstance(obj, str):
        for s in secrets:
            if s:
                obj = obj.replace(s, "***")
        return obj
    return obj
