"""一键对照：规则档 vs 精修档，并给出这次跑下来的 token / 花费。

用法（充值后直接跑）：
    python scripts/refine_compare.py
    python scripts/refine_compare.py --files data/contracts/raw/zoom-terms.txt

输出：
1. 每份合同：规则命中 N 条 → 精修保留 M 条、删掉 K 条（附理由）
2. 被删掉的每一条都打印 rule_id + 理由 → 直接回答"精修会不会误删"
3. 汇总：本次调用次数、token、按环境变量价格折算的花费（未配价格只报 token）

注意：本脚本会真的调模型（花钱）。没有 key / 余额不足时会走"透传"，不会崩。
"""

from __future__ import annotations

import argparse
import glob
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.detector import detect  # noqa: E402
from src.doc_type import classify  # noqa: E402
from src.llm import refine_detailed  # noqa: E402

DEFAULT_FILES = [
    "data/contracts/raw/zoom-terms.txt",
    "data/contracts/raw/asana-terms.txt",
    "data/contracts/raw/microsoft-services-agreement.txt",
]


def _usage_before() -> tuple[int, int, int]:
    """返回 (调用数, 输入 token, 输出 token)。"""
    n = tin = tout = 0
    path = "data/llm_usage.jsonl"
    if not os.path.exists(path):
        return 0, 0, 0
    with io.open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            n += 1
            tin += int(r.get("prompt_tokens") or 0)
            tout += int(r.get("completion_tokens") or 0)
    return n, tin, tout


def run_one(path: str) -> dict:
    with io.open(path, encoding="utf-8", errors="ignore") as fh:
        text = fh.read()
    dt = classify(text)
    cands = detect(text)
    res = refine_detailed(cands, dt.type)
    return {
        "file": os.path.basename(path),
        "doc_type": dt.type,
        "rule": len(cands),
        "kept": len(res["findings"]),
        "dropped": res["dropped"],
        "used_llm": res["used_llm"],
        "skip": res.get("llm_skip"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", nargs="*", default=None)
    ns = ap.parse_args(argv)
    files = ns.files or [p for p in DEFAULT_FILES if os.path.exists(p)]
    if not files:
        files = sorted(glob.glob("data/contracts/raw/*.txt"))[:3]
    if not files:
        print("没有可用的合同文件（先按 README 的样例准备）")
        return 1

    n0, tin0, tout0 = _usage_before()
    rows = []
    for f in files:
        print(f"\n=== {f} ===")
        r = run_one(f)
        rows.append(r)
        print(f"  规则档 {r['rule']} 条 → 精修后 {r['kept']} 条"
              f"（删除 {len(r['dropped'])}，used_llm={r['used_llm']}）")
        if r["skip"]:
            print(f"  未精修原因：{r['skip']}（disabled=开关关闭 / no_key=没配 key / failed=调用失败）")
        for d in r["dropped"]:
            print(f"  - 删 {d['rule_id']} {d['name']}：{d['reason']}")

    n1, tin1, tout1 = _usage_before()
    calls, tin, tout = n1 - n0, tin1 - tin0, tout1 - tout0
    print("\n=== 汇总 ===")
    print(f"文件 {len(rows)} 份；模型调用 {calls} 次；tokens in={tin} out={tout}")
    price_in = float(os.environ.get("CLAUSEGUARD_PRICE_IN", "0") or 0)
    price_out = float(os.environ.get("CLAUSEGUARD_PRICE_OUT", "0") or 0)
    if price_in or price_out:
        print(f"按 输入¥{price_in}/百万、输出¥{price_out}/百万 计：约 ¥"
              f"{tin/1e6*price_in + tout/1e6*price_out:.4f}")
    else:
        print("未配置价格：设 CLAUSEGUARD_PRICE_IN / CLAUSEGUARD_PRICE_OUT（元/百万 token）即可折算")
    print("\n说明：删除的行就是精修的风险——逐条看过再决定要不要放宽提示词。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
