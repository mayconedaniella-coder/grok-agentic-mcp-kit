# grok-agentic-mcp-kit

Lightweight, zero-dependency Python toolkit for building **token-efficient, production-safe agent workflows** with the **Grok API** (`api.x.ai/v1`) and deterministic **MCP-style tool routing**.

## Key Features

- **Retry & Exponential Backoff (`GrokClient`):** Resilient HTTP client for OpenAI-compatible Grok chat/tool completions with jittered retry on `429` / `5xx` responses.
- **Token-Efficient Context Budget (`ContextWindowGuard`):** Automatically compacts older turns while preserving the system prompt and latest user/tool state to prevent context rot and wasted tokens.
- **Deterministic MCP Tool Router (`MCPToolRouter`):** Explicit tool schema validation, strict required-argument enforcement, and structured JSON execution traces.
- **Security-First Secret Redaction (`redact_secrets`):** Masks API keys, Bearer tokens, and JWTs before any telemetry or log output.
- **Built for Grok Build (`AGENTS.md`):** Includes repository-level agent instructions following SpaceXSI best practices.

## Quick Start

```python
from grok_agent_kit import GrokClient, MCPToolRouter, ToolSpec

router = MCPToolRouter()
router.register(
    ToolSpec(
        name="estimate_tokens",
        description="Estimate token count and remaining context budget for a prompt.",
        required_args=("text",),
        handler=lambda text: {"chars": len(text), "approx_tokens": max(1, len(text) // 4)},
    )
)

result = router.dispatch("estimate_tokens", {"text": "Build resilient agent workflows with Grok."})
print(result)
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
