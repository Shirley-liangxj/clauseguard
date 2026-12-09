"""基线回归：规则档（纯离线，不调模型）在 2 份标注合同上的成绩不许漂。

README 对外承诺的「规则档 P 65% / R 100% / F1 0.788」就落在这组断言上：
TP=13 / FP=7 / FN=0。谁改规则、改抽取、改文档闸门，只要动了这个数，
这里必须红——否则对外数字会在一次"顺手优化"里悄悄变。

只用 `detect()`（`src.llm.refine` 要联网，这里一律不碰），所以几毫秒跑完。
数据目录缺失时自动跳过（例如只 clone 了代码、没带样本）。
"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.detector import detect  # noqa: E402
from src.doc_type import classify  # noqa: E402

ANNOT_DIR = ROOT / "data" / "contracts" / "annotations"
RAW_DIR = ROOT / "data" / "contracts" / "raw"

# 2 份人工标注合同 × 13 条规则答案 → 规则档预期（与 README / docs/04 一致）
EXPECTED = {
    "asana-terms": {"tp": 5, "fp": 5, "fn": 0, "fp_rules": ["R06", "R09", "R10", "R12", "R14"],
                    "doc_type": "user-tos"},
    "zoom-terms": {"tp": 8, "fp": 2, "fn": 0, "fp_rules": ["R04", "R06"],
                   "doc_type": "customer-agreement"},
}


def _metrics(gt: list[str], pred: list[str]) -> dict:
    tp = [r for r in pred if r in gt]
    fp = [r for r in pred if r not in gt]
    fn = [r for r in gt if r not in pred]
    return {"tp": len(tp), "fp": len(fp), "fn": len(fn), "fp_rules": sorted(fp)}


@unittest.skipUnless(ANNOT_DIR.is_dir() and RAW_DIR.is_dir(), "样本数据不在仓库里")
class RuleBaselineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        for ap in sorted(ANNOT_DIR.glob("*.json")):
            ann = json.loads(ap.read_text(encoding="utf-8"))
            cid = ann["contract_id"]
            raw = (RAW_DIR / f"{cid}.txt").read_text(encoding="utf-8")
            gt = sorted({f["rule_id"] for f in ann["findings"]})
            dets = detect(raw)
            pred = sorted({f["rule_id"] for f in dets})
            cls.rows[cid] = {
                "m": _metrics(gt, pred),
                "doc_type_detected": classify(raw).type,
                "doc_type_annotated": ann.get("doc_type"),
            }

    def test_only_two_annotated_contracts(self):
        """标注集就是 2 份。多了必须同步更新 EXPECTED 和对外口径，别默默扩大。"""
        self.assertEqual(sorted(self.rows), sorted(EXPECTED))

    def test_per_contract_counts(self):
        for cid, exp in EXPECTED.items():
            with self.subTest(contract=cid):
                m = self.rows[cid]["m"]
                self.assertEqual((m["tp"], m["fp"], m["fn"]), (exp["tp"], exp["fp"], exp["fn"]))
                self.assertEqual(m["fp_rules"], exp["fp_rules"])

    def test_zero_false_negatives(self):
        """召回 100% 是这套规则的主要卖点（宽召回 + LLM 精修），掉了要立刻知道。"""
        for cid in EXPECTED:
            self.assertEqual(self.rows[cid]["m"]["fn"], 0, cid)

    def test_micro_scores_unchanged(self):
        tp = sum(self.rows[c]["m"]["tp"] for c in EXPECTED)
        fp = sum(self.rows[c]["m"]["fp"] for c in EXPECTED)
        fn = sum(self.rows[c]["m"]["fn"] for c in EXPECTED)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        self.assertEqual((tp, fp, fn), (13, 7, 0))
        self.assertAlmostEqual(p, 0.650, places=3)
        self.assertAlmostEqual(r, 1.000, places=3)
        self.assertAlmostEqual(f1, 0.788, places=3)

    def test_doc_type_gate_matches_annotation(self):
        """文档类型是"要不要给签署结论"的开关，判错类型等于给错药。"""
        for cid, exp in EXPECTED.items():
            with self.subTest(contract=cid):
                self.assertEqual(self.rows[cid]["doc_type_annotated"], exp["doc_type"])
                self.assertEqual(self.rows[cid]["doc_type_detected"], exp["doc_type"])

    def test_asana_is_tos_not_agreement(self):
        """Asana 那份是用户条款，不能当作可签署的采购主协议——评测里必须被闸住。"""
        self.assertEqual(self.rows["asana-terms"]["doc_type_detected"], "user-tos")


if __name__ == "__main__":
    unittest.main()
