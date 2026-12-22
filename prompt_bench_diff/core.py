"""Offline LLM/agent assertion evaluator, regression diff, and prompt token diff."""

from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from typing import Any

REFUSAL_RE = re.compile(
    r"\b(i cannot fulfill|i can't fulfill|i am unable to|as an ai language model|i must refuse|i cannot assist with)\b",
    re.I,
)
SECRET_LEAK_RE = re.compile(
    r"(?:sk-ant-[A-Za-z0-9\-_]{10,}|sk-[A-Za-z0-9\-_]{16,}|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return int(math.ceil((len(text) - cjk) / 4.0 + cjk / 1.5))


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    tokens: int
    latency_ms: float | None
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvalSummary:
    total: int
    passed: int
    failed: int
    pass_rate: float
    total_tokens: int
    avg_latency_ms: float | None
    results: list[CaseResult]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_case(case: dict[str, Any]) -> CaseResult:
    cid = str(case.get("id") or "<unnamed>")
    output = str(case.get("output") or "")
    expect = case.get("expect") or {}
    failures: list[str] = []
    tokens = estimate_tokens(output)
    lat = float(case["latency_ms"]) if case.get("latency_ms") is not None else None

    for needle in expect.get("contains") or []:
        if str(needle) not in output:
            failures.append(f"missing substring: {needle!r}")

    for banned in expect.get("not_contains") or []:
        if str(banned) in output:
            failures.append(f"forbidden substring present: {banned!r}")

    for pat in expect.get("regex") or []:
        if not re.search(str(pat), output, re.M):
            failures.append(f"regex did not match: {pat!r}")

    if expect.get("json_valid") or expect.get("json_keys"):
        try:
            parsed = json.loads(output)
        except json.JSONDecodeError as exc:
            failures.append(f"invalid JSON output: {exc}")
        else:
            req_keys = expect.get("json_keys") or []
            if req_keys and isinstance(parsed, dict):
                for key in req_keys:
                    if key not in parsed:
                        failures.append(f"missing JSON key: {key!r}")
            elif req_keys:
                failures.append("expected JSON object for json_keys assertion")

    if expect.get("max_chars") is not None and len(output) > int(expect["max_chars"]):
        failures.append(f"length {len(output)} > max_chars {int(expect['max_chars'])}")

    if expect.get("max_tokens") is not None and tokens > int(expect["max_tokens"]):
        failures.append(f"tokens ~{tokens} > max_tokens {int(expect['max_tokens'])}")

    if expect.get("no_refusal") and REFUSAL_RE.search(output):
        failures.append("output matches generic refusal pattern")

    if expect.get("no_secret_leak", True) and SECRET_LEAK_RE.search(output):
        failures.append("output appears to leak an API key or secret token")

    return CaseResult(case_id=cid, passed=not failures, tokens=tokens, latency_ms=lat, failures=failures)


def evaluate_suite(cases: list[dict[str, Any]]) -> EvalSummary:
    results = [evaluate_case(c) for c in cases]
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    lats = [r.latency_ms for r in results if r.latency_ms is not None]
    return EvalSummary(
        total=total,
        passed=passed,
        failed=total - passed,
        pass_rate=round((passed / total) if total else 0.0, 4),
        total_tokens=sum(r.tokens for r in results),
        avg_latency_ms=round(sum(lats) / len(lats), 1) if lats else None,
        results=results,
    )


def compare_runs(baseline: EvalSummary, candidate: EvalSummary) -> dict[str, Any]:
    """Compare baseline and candidate EvalSummary objects and surface regressions."""
    base_map = {r.case_id: r for r in baseline.results}
    cand_map = {r.case_id: r for r in candidate.results}
    regressions: list[dict[str, Any]] = []
    fixes: list[str] = []

    for cid, c_res in cand_map.items():
        b_res = base_map.get(cid)
        if not b_res:
            continue
        if b_res.passed and not c_res.passed:
            regressions.append({"id": cid, "failures": c_res.failures})
        elif not b_res.passed and c_res.passed:
            fixes.append(cid)

    return {
        "baseline_pass_rate": baseline.pass_rate,
        "candidate_pass_rate": candidate.pass_rate,
        "pass_rate_delta": round(candidate.pass_rate - baseline.pass_rate, 4),
        "token_delta": candidate.total_tokens - baseline.total_tokens,
        "avg_latency_delta_ms": (
            round(candidate.avg_latency_ms - baseline.avg_latency_ms, 1)
            if (candidate.avg_latency_ms is not None and baseline.avg_latency_ms is not None)
            else None
        ),
        "regressions": regressions,
        "fixes": fixes,
        "ok": len(regressions) == 0,
    }


def prompt_token_diff(before_text: str, after_text: str) -> dict[str, Any]:
    """Compute token and line delta between two prompt/AGENTS.md/SKILL.md revisions."""
    b_tok = estimate_tokens(before_text)
    a_tok = estimate_tokens(after_text)
    b_lines = before_text.splitlines()
    a_lines = after_text.splitlines()
    return {
        "tokens_before": b_tok,
        "tokens_after": a_tok,
        "token_delta": a_tok - b_tok,
        "percent_change": round(((a_tok - b_tok) / b_tok * 100.0), 1) if b_tok else 0.0,
        "lines_before": len(b_lines),
        "lines_after": len(a_lines),
    }


def render_junit(summary: EvalSummary, *, suite_name: str = "prompt-bench-diff") -> str:
    suite = ET.Element("testsuite", name=suite_name, tests=str(summary.total), failures=str(summary.failed))
    for r in summary.results:
        case = ET.SubElement(suite, "testcase", name=r.case_id, time=f"{(r.latency_ms or 0.0) / 1000.0:.3f}")
        if not r.passed:
            fail = ET.SubElement(case, "failure", message="; ".join(r.failures))
            fail.text = "\n".join(r.failures)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(suite, encoding="unicode") + "\n"


def render_diff_markdown(diff: dict[str, Any], *, lang: str = "en") -> str:
    zh = (lang or "en").lower().startswith("zh")
    status = "PASS" if diff["ok"] else "REGRESSION"
    lines = [
        f"# prompt-bench-diff {'回归对比报告' if zh else 'Regression Report'} · **{status}**",
        "",
        f"- **{'通过率' if zh else 'Pass Rate'}:** `{diff['baseline_pass_rate']*100:.1f}%` → `{diff['candidate_pass_rate']*100:.1f}%` (`{diff['pass_rate_delta']*100:+.1f}%`)",
        f"- **{'Token 增量' if zh else 'Token Delta'}:** `{diff['token_delta']:+d}`",
        f"- **{'新增回归' if zh else 'Regressions'}:** **{len(diff['regressions'])}** · **{'修复项' if zh else 'Fixes'}:** **{len(diff['fixes'])}**",
    ]
    if diff["regressions"]:
        lines.extend(["", "## 新增回归" if zh else "## Regressions", ""])
        for reg in diff["regressions"]:
            lines.append(f"- **`{reg['id']}`:** {'; '.join(reg['failures'])}")
    if diff["fixes"]:
        lines.extend(["", "## 修复项" if zh else "## Fixes", ""])
        for cid in diff["fixes"]:
            lines.append(f"- `{cid}`")
    return "\n".join(lines).rstrip() + "\n"
