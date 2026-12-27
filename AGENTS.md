# AGENTS.md — Engineering Rules for `grok-agentic-mcp-kit`

## Purpose
Lightweight, zero-dependency Python toolkit for building reliable agentic workflows with the Grok API (`https://api.x.ai/v1`), deterministic MCP-style tool routing, exponential retry backoff, token budget control, and automatic secret redaction.

## Commands
- **Run unit tests:** `python -m unittest discover -s tests -v`
- **Syntax check:** `python -m py_compile src/grok_agent_kit/client.py src/grok_agent_kit/mcp_router.py`

## Architecture & Conventions
- Keep core library (`src/grok_agent_kit/`) strictly zero-dependency (Python 3.10+ stdlib only) for fast cold starts and minimal supply-chain surface.
- Never hardcode API keys or tokens; read `XAI_API_KEY` from environment variables only.
- Apply `redact_secrets()` before logging any tool output, error payload, or trace.
- Every tool registered in `MCPToolRouter` must define an explicit `name`, `description`, `required_args`, and pure handler function.
- Keep unit tests deterministic and offline (mock HTTP transports; never hit live paid APIs in CI).
