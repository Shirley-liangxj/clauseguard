"""评测脚本的口径测试：防「产品拒绝给结论的文档，被拿去撑召回率」再次无声发生。

背景：主评测集 2 份文档里，asana-terms 是终端用户条款（user-tos）。
真实用户在页面传它时 `src/verdict.py` 会判 insufficient，但 `scripts/eval.py`
直接读原文跑规则、不走闸门，于是它照样贡献了 13 条召回里的 5 条。
本测试锁三件事：闸门被算出来、报告里必须点名、纯规则档不联网。
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import eval as ev  # noqa: E402


def _annotation(cid: str) -> dict:
    return json.loads((ev.ANNOT_DIR / f"{cid}.json").read_text(encoding="utf-8"))


class EvalGateTest(unittest.TestCase):
    def test_tos_doc_reports_insufficient_gate(self):
        row = ev.evaluate(_annotation("asana-terms"), use_llm=False)
        self.assertEqual(row["doc_type"], "user-tos")
        self.assertEqual(row["gate"]["code"], "insufficient")

    def test_msa_doc_is_gated_normally(self):
        row = ev.evaluate(_annotation("zoom-terms"), use_llm=False)
        self.assertEqual(row["doc_type"], "customer-agreement")
        self.assertNotEqual(row["gate"]["code"], "insufficient")

    def test_report_names_composition_and_blocked_doc(self):
        rows = [ev.evaluate(_annotation(c), use_llm=False) for c in ("asana-terms", "zoom-terms")]
        md = ev.render_markdown(rows, rules_only=True)
        self.assertIn("样本构成", md)
        self.assertIn("user-tos", md)
        self.assertIn("产品闸门", md)
        self.assertIn("asana-terms", md.split("产品闸门")[1])
        self.assertIn("无法给出签署结论", md)

    def test_rules_only_does_not_change_metrics(self):
        row = ev.evaluate(_annotation("zoom-terms"), use_llm=False)
        self.assertEqual(row["before"], row["after"])


if __name__ == "__main__":
    unittest.main()
