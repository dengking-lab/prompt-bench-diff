"""CLI for prompt-bench-diff."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import compare_runs, evaluate_suite, prompt_token_diff, render_diff_markdown, render_junit
from .mcp_server import serve_stdio


def _load_cases(path_str: str) -> list[dict]:
    raw = Path(path_str).read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if path_str.endswith(".jsonl"):
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    data = json.loads(raw)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("cases"), list):
        return data["cases"]
    raise ValueError(f"Expected JSON array or JSONL cases in {path_str}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prompt-bench-diff", description="Zero-dependency offline LLM eval assertions & regression diff.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    ev = sub.add_parser("eval", help="Run assertions on a JSON/JSONL fixture file.")
    ev.add_argument("cases_file")
    ev.add_argument("--format", choices=["json", "junit"], default="json")

    df = sub.add_parser("diff", help="Compare baseline vs candidate eval JSON/JSONL files.")
    df.add_argument("baseline")
    df.add_argument("candidate")
    df.add_argument("--format", choices=["markdown", "json"], default="markdown")
    df.add_argument("--lang", choices=["en", "zh"], default="en")

    td = sub.add_parser("token-diff", help="Compare token budgets of two prompt/AGENTS.md files.")
    td.add_argument("before")
    td.add_argument("after")

    sub.add_parser("mcp", help="Run stdio MCP server.")
    args = parser.parse_args(argv)

    try:
        if args.command == "mcp":
            return serve_stdio()
        if args.command == "eval":
            summary = evaluate_suite(_load_cases(args.cases_file))
            out = render_junit(summary) if args.format == "junit" else json.dumps(summary.to_dict(), indent=2) + "\n"
            sys.stdout.write(out)
            return 2 if summary.failed else 0
        if args.command == "diff":
            diff = compare_runs(evaluate_suite(_load_cases(args.baseline)), evaluate_suite(_load_cases(args.candidate)))
            out = json.dumps(diff, indent=2) + "\n" if args.format == "json" else render_diff_markdown(diff, lang=args.lang)
            sys.stdout.write(out)
            return 2 if not diff["ok"] else 0
        if args.command == "token-diff":
            res = prompt_token_diff(Path(args.before).read_text(encoding="utf-8"), Path(args.after).read_text(encoding="utf-8"))
            sys.stdout.write(json.dumps(res, indent=2) + "\n")
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
