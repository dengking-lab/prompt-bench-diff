<div align="center">

# prompt-bench-diff

**Zero-dependency offline LLM/agent assertion runner, baseline-vs-candidate regression diff, and prompt token-budget comparator (JUnit XML, CLI, MCP).**

**English** · [简体中文](README.zh-CN.md) · [Browser Token Diff Calculator](https://dengking-lab.github.io/prompt-bench-diff/)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)

</div>

---

Every edit to `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, or a system prompt can silently break JSON formatting, increase latency, trigger refusals, or bloat context cost.

`prompt-bench-diff` runs deterministic offline assertions (`contains`, `not_contains`, `regex`, `json_valid`, `json_keys`, `max_tokens`, `max_chars`, `no_refusal`, `no_secret_leak`) against saved outputs — **zero API spend**.

## Quick Start

```bash
python3 -m prompt_bench_diff eval suite.jsonl --format junit
python3 -m prompt_bench_diff diff baseline.jsonl candidate.jsonl --lang en
python3 -m prompt_bench_diff token-diff AGENTS.v1.md AGENTS.v2.md
python3 -m prompt_bench_diff mcp
```

## License

[MIT](LICENSE)
