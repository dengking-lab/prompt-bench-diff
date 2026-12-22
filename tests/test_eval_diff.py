"""Unit tests for prompt-bench-diff."""

import unittest
import xml.etree.ElementTree as ET

from prompt_bench_diff.core import compare_runs, evaluate_suite, prompt_token_diff, render_diff_markdown, render_junit
from prompt_bench_diff.mcp_server import handle_message


class PromptBenchDiffTests(unittest.TestCase):
    def test_assertions_regression_diff_and_junit(self) -> None:
        base = [
            {"id": "json-format", "output": '{"status":"ok","items":[]}', "latency_ms": 120, "expect": {"json_valid": True, "json_keys": ["status", "items"]}},
            {"id": "no-refusal", "output": "Here is the SQL query: SELECT 1;", "latency_ms": 90, "expect": {"contains": ["SELECT"], "no_refusal": True}},
        ]
        cand = [
            {"id": "json-format", "output": "not valid json", "latency_ms": 200, "expect": {"json_valid": True, "json_keys": ["status", "items"]}},
            {"id": "no-refusal", "output": "Here is the SQL query: SELECT 1;", "latency_ms": 80, "expect": {"contains": ["SELECT"], "no_refusal": True}},
        ]
        bs = evaluate_suite(base)
        cs = evaluate_suite(cand)
        self.assertEqual(bs.pass_rate, 1.0)
        self.assertEqual(cs.failed, 1)

        diff = compare_runs(bs, cs)
        self.assertFalse(diff["ok"])
        self.assertEqual(len(diff["regressions"]), 1)
        self.assertEqual(diff["regressions"][0]["id"], "json-format")
        self.assertIn("REGRESSION", render_diff_markdown(diff, lang="en"))
        self.assertIn("回归对比报告", render_diff_markdown(diff, lang="zh"))

        root = ET.fromstring(render_junit(cs))
        self.assertEqual(root.attrib["failures"], "1")

    def test_token_diff(self) -> None:
        td = prompt_token_diff("Be concise.", "Be concise. Always verify tests and include clickable links.")
        self.assertGreater(td["token_delta"], 0)
        self.assertGreater(td["percent_change"], 0)

    def test_mcp_protocol(self) -> None:
        init = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert init is not None
        self.assertEqual(init["result"]["serverInfo"]["name"], "prompt-bench-diff")
        self.assertIsNone(handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        tools = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert tools is not None
        self.assertEqual(len(tools["result"]["tools"]), 3)


if __name__ == "__main__":
    unittest.main()
