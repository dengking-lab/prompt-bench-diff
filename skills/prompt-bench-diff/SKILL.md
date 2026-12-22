---
name: prompt-bench-diff
description: Run deterministic offline assertions on saved LLM/agent outputs, compare baseline vs candidate eval fixtures for regressions, and measure token deltas between prompt or AGENTS.md revisions.
---

# prompt-bench-diff Skill

Use `prompt-bench-diff` to catch regressions when editing prompts, `AGENTS.md`, `CLAUDE.md`, or model configurations without spending API tokens.

## Quick Commands

```bash
# Run assertions on a JSON/JSONL fixture (JUnit XML for CI)
python3 -m prompt_bench_diff eval suite.jsonl --format junit

# Compare baseline vs candidate runs (exits 2 on regressions)
python3 -m prompt_bench_diff diff baseline.jsonl candidate.jsonl --lang en

# Measure token-budget delta between two prompt revisions
python3 -m prompt_bench_diff token-diff AGENTS.v1.md AGENTS.v2.md
```
