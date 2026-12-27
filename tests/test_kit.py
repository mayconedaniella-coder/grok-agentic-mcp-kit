import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from grok_agent_kit import ContextWindowGuard, GrokClient, MCPToolRouter, ToolSpec, redact_secrets


class TestGrokAgentKit(unittest.TestCase):
    def test_redact_secrets_masks_tokens(self):
        sample = "xai-1234567890abcdefghij Bearer supersecrettoken12345"
        cleaned = redact_secrets(sample)
        self.assertIn("[REDACTED_XAI_KEY]", cleaned)
        self.assertIn("Bearer [REDACTED_TOKEN]", cleaned)
        self.assertNotIn("supersecrettoken12345", cleaned)

    def test_mcp_router_dispatch_and_validation(self):
        router = MCPToolRouter()
        router.register(
            ToolSpec(
                name="word_count",
                description="Count words in text",
                required_args=("text",),
                handler=lambda text: len(text.split()),
            )
        )
        ok = router.dispatch("word_count", {"text": "build with grok"})
        self.assertEqual(ok, {"ok": True, "tool": "word_count", "result": 3})

        missing = router.dispatch("word_count", {})
        self.assertFalse(missing["ok"])
        self.assertIn("missing_args:text", missing["error"])

        unknown = router.dispatch("nope", {})
        self.assertFalse(unknown["ok"])

    def test_context_window_guard_preserves_system_and_latest(self):
        guard = ContextWindowGuard(max_tokens=256, chars_per_token=4)
        msgs = [{"role": "system", "content": "You are a concise coding agent."}]
        for i in range(20):
            msgs.append({"role": "user", "content": f"Message {i}: " + ("x" * 120)})
        compacted = guard.compact(msgs)
        self.assertEqual(compacted[0]["role"], "system")
        self.assertIn("Message 19", compacted[-1]["content"])
        self.assertLessEqual(guard.estimate_tokens(compacted), 256)

    def test_grok_client_retries_on_429_and_succeeds(self):
        calls = {"n": 0}

        def fake_transport(_req, _timeout):
            calls["n"] += 1
            if calls["n"] == 1:
                return 429, "{}"
            return 200, json.dumps({"choices": [{"message": {"content": "ok"}}]})

        client = GrokClient(
            api_key="xai-test-local-only",
            max_retries=3,
            backoff_base_s=0.01,
            transport=fake_transport,
        )
        res = client.chat([{"role": "user", "content": "ping"}])
        self.assertEqual(calls["n"], 2)
        self.assertEqual(res["choices"][0]["message"]["content"], "ok")


if __name__ == "__main__":
    unittest.main()
