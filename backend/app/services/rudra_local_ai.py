"""Optional local inference probe. Rule-based RUDRA stays active when no model is connected.

This module never downloads a model and never calls a paid API.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from app.core.config import settings

_CACHE: dict | None = None
_CACHE_AT = 0.0

PROBE_URLS = (
    "http://host.docker.internal:11434",
    "http://127.0.0.1:11434",
)


def _probe(base_url: str) -> list[str]:
    req = urllib.request.Request(base_url.rstrip("/") + "/api/tags", method="GET")
    with urllib.request.urlopen(req, timeout=0.4) as res:
        payload = json.loads(res.read().decode() or "{}")
    names = []
    for row in payload.get("models") or []:
        name = str(row.get("name") or "").strip()
        if name:
            names.append(name)
    return names


def local_ai_status() -> dict:
    global _CACHE, _CACHE_AT
    now = time.monotonic()
    if _CACHE is not None and now - _CACHE_AT < 30:
        return dict(_CACHE)
    status = _probe_status()
    _CACHE = status
    _CACHE_AT = now
    return dict(status)


def _probe_status() -> dict:
    configured = (settings.ollama_base_url or "").strip()
    urls = [configured] if configured else []
    urls.extend(url for url in PROBE_URLS if url not in urls)
    models: list[str] = []
    reached = None
    last_error = "Ollama is not running."
    for url in urls:
        try:
            models = _probe(url)
            reached = url
            last_error = ""
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_error = str(exc.reason if isinstance(exc, urllib.error.URLError) else exc)

    wanted = (settings.rudra_local_model or "").strip()
    model_ready = bool(wanted and any(wanted == name or name.startswith(wanted) for name in models))
    enabled = bool(settings.rudra_local_ai)
    available = bool(reached and model_ready and enabled)
    if not reached:
        reason = "Local Ollama runtime is not reachable. Deterministic workflows stay active."
    elif not models:
        reason = "Ollama is reachable but no local model is installed. No model was downloaded."
    elif wanted and not model_ready:
        reason = f"Configured model {wanted} is not installed. No model was downloaded."
    elif not enabled:
        reason = "Local model support is installed but disabled. Rule-based workflows stay active."
    else:
        reason = "Local model is available for optional conversation support. Finance totals stay deterministic."

    return {
        "mode": "rule_based",
        "model_powered": available,
        "local_ai_enabled": enabled,
        "runtime": "ollama",
        "available": bool(reached),
        "base_url_reachable": bool(reached),
        "configured_model": wanted or None,
        "installed_models": models[:12],
        "cpu_count": os.cpu_count() or 0,
        "download_attempted": False,
        "paid_api": False,
        "reason": reason,
    }
