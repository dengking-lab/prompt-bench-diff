<div align="center">

# prompt-bench-diff

**零依赖、零 API 成本的离线 Prompt / Agent 输出回归断言、基线对比与 Token 预算 Diff 工具。**

[English](README.md) · **简体中文** · [浏览器端 Token 对比器](https://dengking-lab.github.io/prompt-bench-diff/?lang=zh)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)

</div>

---

修改 `AGENTS.md` / `SKILL.md` / 系统提示词后，快速验证输出有没有退化（JSON 失效、拒答、密钥泄漏、Token 膨胀），并导出 **JUnit XML** 接入 CI。

## 快速开始

```bash
python3 -m prompt_bench_diff eval suite.jsonl --format junit
python3 -m prompt_bench_diff diff baseline.jsonl candidate.jsonl --lang zh
python3 -m prompt_bench_diff token-diff AGENTS.v1.md AGENTS.v2.md
python3 -m prompt_bench_diff mcp
```

协议：[MIT](LICENSE)
