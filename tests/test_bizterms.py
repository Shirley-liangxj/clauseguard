import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.bizterms import extract  # noqa: E402

RAW = Path(__file__).resolve().parents[1] / "data" / "contracts" / "raw"


def read(name):
    return (RAW / name).read_text(encoding="utf-8")


class BizTermsTest(unittest.TestCase):
    def test_four_fields_on_full_order(self):
        r = extract(read("order-form-sample.txt"))
        self.assertEqual(r["total"], 4)
        self.assertEqual(r["found_count"], 4)
        got = {i["key"]: i["value"] for i in r["items"]}
        self.assertIn("480", got["price"])
        self.assertIn("200", got["quantity"])
        self.assertIn("12 个月", got["term"])
        self.assertIn("自动续约", got["renewal"])

    def test_missing_field_gives_note_not_guess(self):
        r = extract(read("order-form-no-renew.txt"))
        qty = next(i for i in r["items"] if i["key"] == "quantity")
        self.assertFalse(qty["found"])
        self.assertEqual(qty["value"], "")
        self.assertIn("未写", qty["note"])
        self.assertLess(r["found_count"], r["total"])

    def test_scope_refuses_price_judgement(self):
        r = extract(read("order-form-sample.txt"))
        self.assertIn("不做价格高低判断", r["scope"])

    def test_non_order_form_not_extracted(self):
        # 报告层只在 order-form 时输出，这里直接钉住"别的文档给 None"的入口
        from src.report import render_json
        from src.doc_type import classify
        text = read("asana-terms.txt")
        j = render_json(text, [], classify(text))
        self.assertIsNone(j["business_terms"])


if __name__ == "__main__":
    unittest.main()
