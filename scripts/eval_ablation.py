"""归因评测：LLM 精修到底「删对了什么、删错了什么」。

`scripts/eval.py` 只给两档 P/R/F1，回答不了「AI 增量在哪里」。本脚本把每一条
规则命中的命运拆成 6 类，输出逐条归因表 + 汇总计数。

用法：
    python scripts/eval_ablation.py            # 两档跑一遍（需 LLM key）
    python scripts/eval_ablation.py --raw-only  # 只跑规则档（离线，不需 key）

输入：data/contracts/annotations/*.json + data/contracts/raw/*.txt
输出：data/reports/ablation-report.md / .json

归因定义（以"是否在人工金标里"为准）：
    保留正确  gt 且 before 且 after      —— 规则抓到、LLM 没删
    误删      gt 且 before 且非 after     —— 规则抓到、LLM 删错了（最危险）
    规则漏召  gt 且非 before              —— 规则根本没抓到（LLM 不补）
    误报删对  非 gt 且 before 且非 after  —— LLM 的价值所在
    误报未删  非 gt 且 before 且 after    —— LLM 没识别出来的噪声
    凭空新增  非 before 且 after          —— 契约违规（LLM 只删不增）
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

CATS = ["保留正确", "误删", "规则漏召", "误报删对", "误报未删", "凭空新增"]


def attribute(gt: set, before: set, after: set) -> tuple[list[dict], dict]:
    """逐条归因 + 计数。"""
    rows = []
    counts = {c: 0 for c in CATS}
    for rid in sorted(gt | before | after):
        is_gt, in_before, in_after = rid in gt, rid in before, rid in after
        if is_gt and in_before and in_after:
            cat = "保留正确"
        elif is_gt and in_before and not in_after:
            cat = "误删"
        elif is_gt and not in_before:
            cat = "规则漏召"
        elif not is_gt and in_before and not in_after:
            cat = "误报删对"
        elif not is_gt and in_before and in_after:
            cat = "误报未删"
        else:  # not in_before and in_after
            cat = "凭空新增"
        counts[cat] += 1
        rows.append({"rule_id": rid, "in_gold": is_gt, "before": in_before,
                     "after": in_after, "attr": cat})
    return rows, counts


def micro(pairs: list[tuple[set, set]]) -> dict:
    tp = fp = fn = 0
    for gt, pred in pairs:
        tp += len(gt & pred)
        fp += len(pred - gt)
        fn += len(gt - pred)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1}


def main() -> int:
    raw_only = "--raw-only" in sys.argv
    cases = []
    for path in sorted(ANNOT_DIR.glob("*.json")):
        ann = json.loads(path.read_text(encoding="utf-8"))
        cid = ann["contract_id"]
        gt = {f["rule_id"] for f in ann["findings"]}
        text = (RAW_DIR / f"{cid}.txt").read_text(encoding="utf-8")
        dets = detect(text)
        before = {f["rule_id"] for f in dets}
        if raw_only:
            after = set(before)
            note = "raw-only（未调用 LLM）"
        else:
            refined = refine(dets, classify(text).type)
            after = {f["rule_id"] for f in refined}
            note = "规则 + LLM 精修"
        rows, counts = attribute(gt, before, after)
        cases.append({"contract_id": cid, "gt": gt, "before": before,
                      "after": after, "rows": rows, "counts": counts, "note": note})
        print(f"[{cid}] gt={len(gt)} before={len(before)} after={len(after)}  {note}")

    pairs_before = [(c["gt"], c["before"]) for c in cases]
    pairs_after = [(c["gt"], c["after"]) for c in cases]
    mb, ma = micro(pairs_before), micro(pairs_after)
    total = {c: sum(x["counts"][c] for x in cases) for c in CATS}

    lines = ["# LLM 精修归因报告", "",
             f"样本：{len(cases)} 份合同（{', '.join(c['contract_id'] for c in cases)}）", ""]
    lines += ["## 汇总", "",
              "| 档位 | TP | FP | FN | P | R | F1 |",
              "|---|---|---|---|---|---|---|",
              f"| 纯规则 | {mb['tp']} | {mb['fp']} | {mb['fn']} | {mb['precision']:.3f} | {mb['recall']:.3f} | {mb['f1']:.3f} |",
              f"| 规则+精修 | {ma['tp']} | {ma['fp']} | {ma['fn']} | {ma['precision']:.3f} | {ma['recall']:.3f} | {ma['f1']:.3f} |",
              "", "## 归因计数", "",
              "| 归因 | 条数 | 说明 |", "|---|---|---|",
              f"| 保留正确 | {total['保留正确']} | 金标风险，规则抓到且 LLM 没删 |",
              f"| 误删 | {total['误删']} | 金标风险，被 LLM 删掉（直接损失召回） |",
              f"| 规则漏召 | {total['规则漏召']} | 金标风险，规则阶段就没抓到（LLM 不补） |",
              f"| 误报删对 | {total['误报删对']} | 非金标，被 LLM 删掉（精确率的来源） |",
              f"| 误报未删 | {total['误报未删']} | 非金标，LLM 没识别 |",
              f"| 凭空新增 | {total['凭空新增']} | 违反“只删不增”契约 |",
              "", "## 逐条", ""]
    for c in cases:
        lines += [f"### {c['contract_id']}（{c['note']}）", "",
                  "| 规则 | 在金标 | 精修前 | 精修后 | 归因 |", "|---|---|---|---|---|"]
        for r in c["rows"]:
            mark = lambda b: "✅" if b else "—"
            lines.append(f"| {r['rule_id']} | {mark(r['in_gold'])} | {mark(r['before'])} | {mark(r['after'])} | {r['attr']} |")
        lines.append("")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "ablation-report.md").write_text("\n".join(lines), encoding="utf-8")
    (REPORT_DIR / "ablation-report.json").write_text(
        json.dumps({"before": mb, "after": ma, "counts": total,
                    "cases": [{k: (sorted(v) if isinstance(v, set) else v) for k, v in c.items()} for c in cases]},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n规则档: P %.3f R %.3f F1 %.3f" % (mb["precision"], mb["recall"], mb["f1"]))
    print("精修档: P %.3f R %.3f F1 %.3f" % (ma["precision"], ma["recall"], ma["f1"]))
    print("归因:", total)
    print("报告: data/reports/ablation-report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
