"""Core helpers for safe project access and AI requests."""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Iterable


def safe_project_path(root: str | Path, relative_path: str) -> Path:
    """Resolve a project-relative path and reject traversal outside root."""
    base = Path(root).expanduser().resolve()
    candidate = (base / relative_path).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError("Path is outside the selected project") from exc
    return candidate


def list_project_files(root: str | Path) -> list[str]:
    base = Path(root).expanduser().resolve()
    if not base.exists():
        return []
    ignored = {".git", ".venv", "__pycache__"}
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*")
                  if p.is_file() and not any(part in ignored for part in p.relative_to(base).parts))


def chat_completion(base_url: str, api_key: str, model: str,
                    messages: Iterable[dict], timeout: int = 90) -> str:
    """Call an OpenAI-compatible chat completions endpoint."""
    endpoint = base_url.strip().rstrip("/")
    if not endpoint:
        raise ValueError("Set an API base URL in Settings")
    if not model.strip():
        raise ValueError("Set a model name in Settings")
    if not endpoint.endswith("/chat/completions"):
        endpoint += "/chat/completions"
    body = json.dumps({"model": model.strip(), "messages": list(messages),
                       "temperature": 0.2}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"AI service returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach AI service: {exc.reason}") from exc
    try:
        return str(payload["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("AI service returned an unexpected response") from exc
