from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Callable


class ContextWindowGuard:
    """Keep agent message histories within a strict token budget while preserving system + latest turns."""

    def __init__(self, max_tokens: int = 8000, chars_per_token: int = 4) -> None:
        if max_tokens < 256:
            raise ValueError("max_tokens must be >= 256")
        self.max_tokens = max_tokens
        self.chars_per_token = chars_per_token

    def estimate_tokens(self, messages: list[dict[str, Any]]) -> int:
        total_chars = sum(len(str(m.get("content", ""))) for m in messages)
        return max(1, (total_chars + self.chars_per_token - 1) // self.chars_per_token)

    def compact(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if self.estimate_tokens(messages) <= self.max_tokens:
            return list(messages)
        system = [m for m in messages if m.get("role") == "system"]
        non_system = [m for m in messages if m.get("role") != "system"]
        kept: list[dict[str, Any]] = []
        for msg in reversed(non_system):
            candidate = system + list(reversed(kept + [msg]))
            if self.estimate_tokens(candidate) <= self.max_tokens or not kept:
                kept.append(msg)
            else:
                break
        return system + list(reversed(kept))


class GrokClient:
    """Zero-dependency OpenAI-compatible HTTP client for Grok API with exponential backoff."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = "https://api.x.ai/v1",
        model: str = "grok-4",
        max_retries: int = 3,
        backoff_base_s: float = 0.5,
        transport: Callable[[urllib.request.Request, float], tuple[int, str]] | None = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("XAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_retries = max(1, max_retries)
        self.backoff_base_s = backoff_base_s
        self._transport = transport or self._default_transport

    @staticmethod
    def _default_transport(req: urllib.request.Request, timeout_s: float) -> tuple[int, str]:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return resp.status, resp.read().decode("utf-8")

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
        timeout_s: float = 30.0,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise ValueError("Missing XAI_API_KEY environment variable")

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools

        body = json.dumps(payload).encode("utf-8")
        last_err: Exception | None = None

        for attempt in range(self.max_retries):
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                method="POST",
            )
            try:
                status, raw = self._transport(req, timeout_s)
                if status in (429, 500, 502, 503, 504):
                    raise urllib.error.HTTPError(req.full_url, status, "retryable", {}, None)
                return json.loads(raw)
            except (urllib.error.HTTPError, urllib.error.URLError) as exc:
                last_err = exc
                code = getattr(exc, "code", None)
                if code is not None and code not in (429, 500, 502, 503, 504):
                    raise
                if attempt + 1 < self.max_retries:
                    time.sleep(self.backoff_base_s * (2**attempt))

        assert last_err is not None
        raise last_err
