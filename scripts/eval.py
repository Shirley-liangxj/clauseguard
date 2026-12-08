"""评测脚本：把「人工标注」当标准答案，算关键词引擎 + LLM 精修的召回/精确率/F1。

用法：python scripts/eval.py
输入：data/contracts/annotations/*.json（人工标准答案）+ data/contracts/raw/*.txt（原文）
输出：data/reports/eval-report.md + eval-report.json

对比两档指标：
- 精修前 = 纯关键词预筛（detect）
- 精修后 = 关键词预筛 + LLM 精修（detect + refine）

这是第 5/6 步的核心：没有它，规则改好改坏都不知道，更没法在简历里写「召回 100%、精确率 100%」这种硬数字。
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.detector import detect  # noqa: E402
from src.doc_type import classify  # noqa: E402
from src.llm import refine  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANNOT_DIR = ROOT / "data" / "contracts" / "annotations"
RAW_DIR = ROOT / "data" / "contracts" / "raw"
REPORT_DIR = ROOT / "data" / "reports"


def _metrics(ground_truth: list[str], predicted: list[str]) -> dict:
    tp = [r for r in predicted if r in ground_truth]
    fp = [r for r in predicted if r not in ground_truth]
    fn = [r for r in ground_truth if r not in predicted]
    precision = len(tp) / len(predicted) if predicted else 0.0
    recall = len(tp) / len(ground_truth) if ground_truth else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def evaluate(annotation: dict) -> dict:
    cid = annotation["contract_id"]
    ground_truth = sorted({f["rule_id"] for f in annotation["findings"]})
    raw_text = (RAW_DIR / f"{cid}.txt").read_text(encoding="utf-8")

    detections = detect(raw_text)
    before_ids = sorted({f["rule_id"] for f in detections})
    doctype = classify(raw_text)
    refined = refine(detections, doctype.type)
    after_ids = sorted({f["rule_id"] for f in refined})

    return {
        "contract_id": cid,
        "doc_type": annotation.get("doc_type", doctype.type),
        "ground_truth": ground_truth,
        "before": _metrics(ground_truth, before_ids),
        "after": _metrics(ground_truth, after_ids),
    }


def _micro(rows: list[dict], stage: str) -> dict:
    tp = sum(len(r[stage]["tp"]) for r in rows)
    fp = sum(len(r[stage]["fp"]) for r in rows)
    fn = sum(len(r[stage]["fn"]) for r in rows)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def render_markdown(rows: list[dict]) -> str:
    import datetime

    before = _micro(rows, "before")
    after = _micro(rows, "after")

    lines = ["# 规则引擎评测报告", ""]
    lines.append(f"评测日期：{datetime.date.today().isoformat()}")
    lines.append(f"样本数：{len(rows)} 份已标注合同")
    lines.append("")

    lines.append("## 汇总指标（精修前 → 精修后）")
    lines.append("")
    lines.append("| 指标 | 精修前（纯关键词） | 精修后（+LLM） |")
    lines.append("|---|---|---|")
    lines.append(
        f"| 精确率 Precision | {before['precision']:.1%}（{before['tp']}/{before['tp'] + before['fp']}）"
        f" | {after['precision']:.1%}（{after['tp']}/{after['tp'] + after['fp']}） |"
    )
    lines.append(
        f"| 召回率 Recall | {before['recall']:.1%}（{before['tp']}/{before['tp'] + before['fn']}）"
        f" | {after['recall']:.1%}（{after['tp']}/{after['tp'] + after['fn']}） |"
    )
    lines.append(f"| F1 | {before['f1']:.3f} | {after['f1']:.3f} |")
    lines.append("")

    lines.append("## 分合同明细")
    lines.append("")
    lines.append("| 合同 | 类型 | 标注 | 精修前(报/对/误/漏) | 精修前P/R | 精修后(报/对/误/漏) | 精修后P/R |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        b, a = r["before"], r["after"]
        b_fp = ",".join(b["fp"]) or "—"
        b_fn = ",".join(b["fn"]) or "—"
        a_fp = ",".join(a["fp"]) or "—"
        a_fn = ",".join(a["fn"]) or "—"
        lines.append(
            f"| {r['contract_id']} | {r['doc_type']} | {len(r['ground_truth'])} "
            f"| {len(b['tp']) + len(b['fp'])}/{len(b['tp'])}/{b_fp}/{b_fn} "
            f"| {b['precision']:.0%}/{b['recall']:.0%} "
            f"| {len(a['tp']) + len(a['fp'])}/{len(a['tp'])}/{a_fp}/{a_fn} "
            f"| {a['precision']:.0%}/{a['recall']:.0%} |"
        )
    lines.append("")
    lines.append("（报=引擎报出的条数，对=真阳性TP，误=误报FP，漏=漏报FN；P=精确率，R=召回率）")
    lines.append("")

    lines.append("## 结论")
    lines.append("")
    # 结论按真实数字生成，别写死"召回不变"——实测精修会误删低风险条款
    b_p, a_p = before["precision"], after["precision"]
    b_r, a_r = before["recall"], after["recall"]
    if b_p < 0.9:
        lines.append(f"- 精修前精确率 {b_p:.0%}：信号偏宽，关键词把语境不符的条款也报了 → 交给 LLM 精修删。")
    if b_r < 0.95:
        lines.append(f"- 精修前召回率 {b_r:.0%}：漏报说明信号没覆盖真实合同的说法（同义词缺失），回 rules.py 补信号。")
    if a_p > b_p:
        lines.append(f"- 精修后精确率 {b_p:.0%} → {a_p:.0%}：误报被清掉，这是两段式的主要收益。")
    if a_r < b_r:
        missed = round((b_r - a_r) * 100, 1)
        lines.append(
            f"- 精修后召回率 {b_r:.0%} → {a_r:.0%}（−{missed} pt）：模型会误删真阳性。"
            "当前设计接受这个代价，但必须确认**被删掉的是低风险条款**；"
            "高危条款若被删，属于阻断级问题，要改 prompt 而不是改标注。"
        )
    lines.append("- 关键词预筛只负责『高召回』，精确率交给 LLM 精修；两段式让两者各司其职。")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    rows = []
    for ap in sorted(ANNOT_DIR.glob("*.json")):
        annotation = json.loads(ap.read_text(encoding="utf-8"))
        rows.append(evaluate(annotation))

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    md = render_markdown(rows)
    (REPORT_DIR / "eval-report.md").write_text(md, encoding="utf-8")
    (REPORT_DIR / "eval-report.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(md)


if __name__ == "__main__":
    main()
