from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

_SECRET_PATTERNS = (
    (re.compile(r"\bxai-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_XAI_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,45}\b"), "[REDACTED_GCP_KEY]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}", re.I), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
)


def redact_secrets(text: str) -> str:
    """Redact common API keys, bearer tokens, and JWTs from logs or tool traces."""
    out = str(text)
    for pattern, replacement in _SECRET_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    required_args: tuple[str, ...]
    handler: Callable[..., Any]

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {arg: {"type": "string"} for arg in self.required_args},
                    "required": list(self.required_args),
                },
            },
        }


class MCPToolRouter:
    """Deterministic MCP-style tool registry and dispatcher with schema validation."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if not re.match(r"^[a-z][a-z0-9_-]{1,63}$", spec.name):
            raise ValueError(f"Invalid tool name: {spec.name!r}")
        self._tools[spec.name] = spec

    def list_schemas(self) -> list[dict[str, Any]]:
        return [spec.to_openai_schema() for spec in self._tools.values()]

    def dispatch(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in self._tools:
            return {"ok": False, "error": f"unknown_tool:{name}"}
        spec = self._tools[name]
        missing = [arg for arg in spec.required_args if arg not in arguments]
        if missing:
            return {"ok": False, "error": f"missing_args:{','.join(missing)}"}
        try:
            result = spec.handler(**arguments)
            return {"ok": True, "tool": name, "result": result}
        except Exception as exc:
            return {"ok": False, "tool": name, "error": redact_secrets(str(exc))}
