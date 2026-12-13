"""最小可用的审查 Agent：显式工具调用 + 可回放的执行轨迹。

为什么要有这一层（而不是直接调函数）：

- 面试里被问"你这算 Agent 还是脚本"，光说"我用了 Agent"没用。这里每一步都是
  `工具名 + 入参 + 观察结果`，轨迹能存成 JSON、能重放，和脚本的函数调用链区分开。
- 计划器（planner）是确定性的：`inspect → scan → check_missing → rank → draft → verdict`。
  确定性计划不等于"没有 Agent"，它等于"在模型不可用时不赌运气"——线上默认就是这条路径。
- 模型只在 `plan_with_llm()` 里出现，且必须显式开关 `CLAUSEGUARD_AGENT_LLM=1`。
  当前默认关闭（用户 12-11 指令：模型层等充值）。

借鉴的三个开源实现（都在 GitHub，读了它们的工具拆分）：
- https://github.com/CSlawyer1985/contract-review-pro  （7 步工作流、审查门禁）
- https://github.com/evolsb/claude-legal-skill        （CUAD 分类、market benchmark、redline）
- https://github.com/zubair-trabzada/ai-legal-claude  （多 skill、并行子任务、PDF 报告）

本文件不引入任何依赖，也不联网。
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

from .completeness import check as check_completeness
from .detector import detect
from .doc_type import classify
from .report import render_json

ALLOWED_TOOLS = ("inspect", "scan", "check_missing", "rank", "draft", "verdict")
MAX_STEPS = 12


@dataclass
class Step:
    n: int
    tool: str
    args: dict
    observation: str
    ms: int

    def as_dict(self) -> dict:
        return {"n": self.n, "tool": self.tool, "args": self.args,
                "observation": self.observation, "ms": self.ms}


@dataclass
class Trace:
    steps: list[Step] = field(default_factory=list)
    state: dict = field(default_factory=dict)

    def add(self, tool: str, args: dict, obs: str, ms: int) -> None:
        if tool not in ALLOWED_TOOLS:
            raise ValueError(f"未知工具：{tool}")
        self.steps.append(Step(len(self.steps) + 1, tool, args, obs, ms))

    def as_dict(self) -> dict:
        return {"steps": [s.as_dict() for s in self.steps],
                "state": self.state}


def _timed(fn, *a, **kw):
    t0 = time.perf_counter()
    out = fn(*a, **kw)
    return out, int((time.perf_counter() - t0) * 1000)


# ---- 工具层：每个工具只做一件事，返回值必须是可序列化的 ----------------


def tool_inspect(text: str) -> dict:
    dt = classify(text)
    return {"doc_type": dt.type, "warning": dt.warning, "chars": len(text),
            "paragraphs": text.count("\n\n") + 1}


def tool_scan(text: str) -> list[dict]:
    """给轨迹看的精简视图；完整 finding 见 detect() 的原始输出。"""
    out = []
    for f in detect(text):
        out.append({"rule_id": f["rule_id"], "name": f["name"],
                    "severity": f["severity"], "layer": f["layer"],
                    "clause": (f.get("locator") or {}).get("clause") or "未编号",
                    "quote": f["quote"][:80]})
    return out


def tool_check_missing(text: str, doc_type: str) -> dict:
    items = check_completeness(text, doc_type)
    missing = [i for i in items if i.get("status") == "missing"]
    return {"total": len(items), "missing": len(missing),
            "high_risk_missing": sum(1 for i in missing if i.get("high_risk")),
            "items": [{"id": i["rule_id"], "name": i["name"],
                       "status": i["status"]} for i in items]}


def tool_rank(findings: list[dict], top_n: int = 3) -> list[dict]:
    order = {"high": 0, "medium": 1, "low": 2}
    ranked = sorted(findings, key=lambda f: (order.get(f["severity"], 9), f["rule_id"]))
    return ranked[:top_n]


def tool_draft(findings: list[dict], ranked: list[dict]) -> list[dict]:
    by_id = {f["rule_id"]: f for f in findings}
    out = []
    for r in ranked:
        f = by_id.get(r["rule_id"], {})
        out.append({"rule_id": r["rule_id"], "clause": r["clause"],
                    "quote": f.get("quote", ""), "suggestion": f.get("suggestion", "")})
    return out


def tool_verdict(text: str, findings: list[dict], doc_type: str) -> dict:
    payload = render_json(text, findings, classify(text), source="agent")
    return {"verdict": payload["verdict"], "risk_score": payload["risk_score"],
            "counts": payload["counts"], "top3": payload["top3"],
            "completeness_summary": payload["completeness_summary"]}


# ---- 计划层 ----------------------------------------------------------


def run(text: str, trace: Trace | None = None) -> dict:
    """确定性计划：不依赖模型，失败也不静默。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("合同文本为空：Agent 拒绝在没有输入的情况下产出结论")

    trace = trace or Trace()
    steps = 0

    def step(tool: str, args: dict, fn, *a, **kw):
        nonlocal steps
        if steps >= MAX_STEPS:
            raise RuntimeError(f"超过最大步数 {MAX_STEPS}，疑似计划器打转")
        out, ms = _timed(fn, *a, **kw)
        trace.add(tool, args, _brief(out), ms)
        steps += 1
        return out

    info = step("inspect", {"chars": len(text)}, tool_inspect, text)
    trace.state["doc_type"] = info["doc_type"]

    # scan 只在轨迹里留精简视图，结论仍用 detect() 的完整 finding
    t0 = time.perf_counter()
    raw = detect(text)
    trace.add("scan", {"doc_type": info["doc_type"]},
              _brief([{"rule_id": f["rule_id"], "severity": f["severity"],
                       "clause": (f.get("locator") or {}).get("clause") or "未编号"}
                      for f in raw]),
              int((time.perf_counter() - t0) * 1000))
    steps += 1
    findings = [{"rule_id": f["rule_id"], "severity": f["severity"],
                 "layer": f["layer"],
                 "clause": (f.get("locator") or {}).get("clause") or "未编号"}
                for f in raw]
    trace.state["found"] = len(raw)

    missing = step("check_missing", {"doc_type": info["doc_type"]},
                   tool_check_missing, text, info["doc_type"])
    trace.state["missing"] = missing["missing"]

    ranked = step("rank", {"top_n": 3}, tool_rank, findings)
    trace.state["top3"] = [r["rule_id"] for r in ranked]

    drafts = step("draft", {"count": len(ranked)}, tool_draft,
                  [{**f, "quote": q.get("quote", ""), "suggestion": q.get("suggestion", "")}
                   for f, q in zip(findings, raw)], ranked)

    # verdict 必须最后一步：结论只能有一个出口（src/report.py）
    verdict = step("verdict", {"doc_type": info["doc_type"]}, tool_verdict,
                   text, raw, info["doc_type"])

    return {"doc_type": info["doc_type"], "verdict": verdict["verdict"],
            "risk_score": verdict["risk_score"], "counts": verdict["counts"],
            "must_fix": drafts, "completeness": missing,
            "steps": len(trace.steps), "trace": trace.as_dict()}


def plan_with_llm(text: str, trace: Trace | None = None) -> dict:
    """留给模型接管计划器的位置：现在明确抛错，不假装支持。"""
    if os.environ.get("CLAUSEGUARD_AGENT_LLM") != "1":
        raise RuntimeError("模型计划器未启用：请设 CLAUSEGUARD_AGENT_LLM=1 后再调用")
    raise NotImplementedError("模型计划器尚未实现（默认走 run() 的确定性路径）")


def _brief(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= 160 else s[:157] + "..."


def main(argv: list[str] | None = None) -> int:
    import argparse
    import io

    ap = argparse.ArgumentParser(description="ClauseGuard 审查 Agent（确定性计划）")
    ap.add_argument("--file", required=True)
    ap.add_argument("--trace", help="把执行轨迹写到这个 JSON 文件")
    ns = ap.parse_args(argv)

    with io.open(ns.file, encoding="utf-8", errors="ignore") as fh:
        text = fh.read()
    out = run(text)
    if ns.trace:
        with io.open(ns.trace, "w", encoding="utf-8") as fh:
            json.dump(out["trace"], fh, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "trace"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
