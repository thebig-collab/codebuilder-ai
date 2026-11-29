"""Core helpers for safe project access and multi-provider AI requests."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable

PROVIDER_DEFAULTS = {
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "requires_key": True,
    },
    "Google Gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-2.0-flash",
        "requires_key": True,
    },
    "Ollama (Local)": {
        "base_url": "http://localhost:11434",
        "model": "llama3.2",
        "requires_key": False,
    },
}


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


def search_project_files(root: str | Path, query: str, max_results: int = 100) -> list[tuple[str, int, str]]:
    """Search text files inside a project without following paths outside its root."""
    needle = (query or "").strip().casefold()
    if not needle:
        return []
    if max_results < 1:
        return []
    base = Path(root).expanduser().resolve()
    if not base.is_dir():
        return []
    ignored = {".git", ".venv", "__pycache__", "node_modules", "dist", "build"}
    results: list[tuple[str, int, str]] = []
    for file_path in sorted(base.rglob("*")):
        if not file_path.is_file():
            continue
        try:
            relative = file_path.relative_to(base)
            if any(part in ignored for part in relative.parts):
                continue
            safe_path = safe_project_path(base, relative.as_posix())
            if safe_path.is_symlink() or safe_path.stat().st_size > 1_000_000:
                continue
            content = safe_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError):
            continue
        for line_number, line in enumerate(content.splitlines(), 1):
            if needle in line.casefold():
                results.append((relative.as_posix(), line_number, line.strip()[:300]))
                if len(results) >= max_results:
                    return results
    return results


def _read_json_response(request: urllib.request.Request, timeout: int) -> dict:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1200]
        if exc.code == 429:
            raise RuntimeError(
                "AI service returned HTTP 429 (quota/rate limit). Check your provider billing, "
                "credits, and usage limits. Details: " + detail
            ) from exc
        raise RuntimeError(f"AI service returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise RuntimeError(f"Could not reach AI service: {reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("AI service returned invalid JSON") from exc


def chat_completion(base_url: str, api_key: str, model: str,
                    messages: Iterable[dict], timeout: int = 90,
                    provider: str = "OpenAI") -> str:
    """Send a chat request to OpenAI, Gemini, or a local Ollama server."""
    provider = (provider or "OpenAI").strip()
    endpoint = (base_url or "").strip().rstrip("/")
    model = (model or "").strip()
    key = (api_key or "").strip()
    messages = list(messages)

    if provider not in PROVIDER_DEFAULTS:
        raise ValueError(f"Unsupported AI provider: {provider}")
    if not endpoint:
        raise ValueError("Set an API base URL in AI Settings")
    if not model:
        raise ValueError("Set a model name in AI Settings")

    if provider == "OpenAI":
        if not endpoint.endswith("/chat/completions"):
            endpoint += "/chat/completions"
        body = json.dumps({
            "model": model, "messages": messages, "temperature": 0.2
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
        payload = _read_json_response(request, timeout)
        try:
            return str(payload["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("OpenAI-compatible service returned an unexpected response") from exc

    if provider == "Google Gemini":
        if not key:
            raise ValueError("Google Gemini requires an API key. Add one in AI Settings.")
        system_parts = []
        contents = []
        for item in messages:
            role = item.get("role", "user")
            content = str(item.get("content", ""))
            if role == "system":
                system_parts.append({"text": content})
            else:
                contents.append({
                    "role": "model" if role == "assistant" else "user",
                    "parts": [{"text": content}],
                })
        if not contents:
            contents.append({"role": "user", "parts": [{"text": "Hello"}]})
        url = (f"{endpoint}/models/{urllib.parse.quote(model, safe='')}:generateContent"
               f"?key={urllib.parse.quote(key, safe='')}")
        request_body = {"contents": contents, "generationConfig": {"temperature": 0.2}}
        if system_parts:
            request_body["systemInstruction"] = {"parts": system_parts}
        request = urllib.request.Request(
            url, data=json.dumps(request_body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST"
        )
        payload = _read_json_response(request, timeout)
        try:
            return "".join(part.get("text", "") for part in
                           payload["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError) as exc:
            feedback = payload.get("promptFeedback", {})
            raise RuntimeError(f"Gemini returned no text response. {feedback}") from exc

    # Ollama uses its local native chat API and does not require a cloud API key.
    url = endpoint if endpoint.endswith("/api/chat") else endpoint + "/api/chat"
    request = urllib.request.Request(
        url,
        data=json.dumps({"model": model, "messages": messages, "stream": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    payload = _read_json_response(request, timeout)
    try:
        return str(payload["message"]["content"])
    except (KeyError, TypeError) as exc:
        raise RuntimeError("Ollama returned an unexpected response. Is the model installed?") from exc
