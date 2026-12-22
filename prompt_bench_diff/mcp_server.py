"""Zero-dependency stdio MCP server for prompt-bench-diff."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .core import compare_runs, evaluate_suite, prompt_token_diff

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "evaluate_prompt_cases",
        "description": "Evaluate saved LLM or agent output fixtures against deterministic assertions (contains, regex, json_valid, json_keys, max_tokens, no_refusal, no_secret_leak).",
        "inputSchema": {
            "type": "object",
            "properties": {"cases": {"type": "array", "items": {"type": "object"}}},
            "required": ["cases"],
        },
    },
    {
        "name": "diff_eval_runs",
        "description": "Compare baseline and candidate eval case arrays to detect regressions, fixes, token deltas, and latency deltas.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "baseline": {"type": "array", "items": {"type": "object"}},
                "candidate": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["baseline", "candidate"],
        },
    },
    {
        "name": "diff_prompt_tokens",
        "description": "Estimate approximate token and line delta between two revisions of agent instructions, AGENTS.md, or SKILL.md.",
        "inputSchema": {
            "type": "object",
            "properties": {"before": {"type": "string"}, "after": {"type": "string"}},
            "required": ["before", "after"],
        },
    },
]


def _text_res(text: str, *, is_error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def handle_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}
    if mid is None:
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION, "capabilities": {"tools": {}}, "serverInfo": {"name": "prompt-bench-diff", "version": __version__}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = str(params.get("name") or "")
        args = params.get("arguments") or {}
        try:
            if name == "evaluate_prompt_cases":
                res = evaluate_suite(list(args["cases"]))
                return {"jsonrpc": "2.0", "id": mid, "result": _text_res(json.dumps(res.to_dict(), indent=2))}
            if name == "diff_eval_runs":
                diff = compare_runs(evaluate_suite(list(args["baseline"])), evaluate_suite(list(args["candidate"])))
                return {"jsonrpc": "2.0", "id": mid, "result": _text_res(json.dumps(diff, indent=2))}
            if name == "diff_prompt_tokens":
                td = prompt_token_diff(str(args["before"]), str(args["after"]))
                return {"jsonrpc": "2.0", "id": mid, "result": _text_res(json.dumps(td, indent=2))}
            return {"jsonrpc": "2.0", "id": mid, "result": _text_res(f"Unknown tool: {name}", is_error=True)}
        except (KeyError, ValueError, TypeError) as exc:
            return {"jsonrpc": "2.0", "id": mid, "result": _text_res(str(exc), is_error=True)}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve_stdio() -> int:
    for line in sys.stdin:
        s = line.strip()
        if not s:
            continue
        try:
            msg = json.loads(s)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()
            continue
        if isinstance(msg, dict):
            resp = handle_message(msg)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
    return 0
