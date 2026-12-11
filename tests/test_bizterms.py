import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.bizterms import extract  # noqa: E402

RAW = Path(__file__).resolve().parents[1] / "data" / "contracts" / "raw"


def read(name):
    return (RAW / name).read_text(encoding="utf-8")


def field(r, key):
    return next(i for i in r["items"] if i["key"] == key)


class BizTermsTest(unittest.TestCase):
    """2026-12-11 Reviewer 复验后重写：原来只断言"缺项"，把 bug 固化成了预期。"""

    def test_all_five_fields_on_full_order(self):
        r = extract(read("order-form-sample.txt"))
        self.assertEqual(r["total"], 5)
        self.assertEqual(r["found_count"], 5)
        self.assertIn("480", field(r, "price")["value"])
        self.assertIn("200", field(r, "quantity")["value"])
        self.assertIn("12 个月", field(r, "term")["value"])
        self.assertIn("60 日", field(r, "payment")["value"])

    def test_no_auto_renew_is_not_read_as_auto_renew(self):
        # 原 bug：标题里"无自动续约"里的"自动续约"被当成肯定句，页面显示反了
        r = extract(read("order-form-no-renew.txt"))
        renew = field(r, "renewal")
        self.assertTrue(renew["found"])
        self.assertFalse(renew["auto_renew"])
        self.assertIn("无自动续约", renew["value"])

    def test_auto_renew_is_true_when_text_says_so(self):
        r = extract(read("order-form-renew-7d.txt"))
        renew = field(r, "renewal")
        self.assertTrue(renew["auto_renew"])
        self.assertIn("自动续约", renew["value"])

    def test_quantity_number_before_unit_is_found(self):
        # 原 bug：只认"账号 200 个"，漏"50 个并发用户"
        r = extract(read("order-form-no-renew.txt"))
        qty = field(r, "quantity")
        self.assertTrue(qty["found"])
        self.assertIn("50", qty["value"])

    def test_payment_term_is_found(self):
        r = extract(read("order-form-renew-7d.txt"))
        pay = field(r, "payment")
        self.assertTrue(pay["found"])
        self.assertIn("45 日", pay["value"])

    def test_missing_field_gives_note_not_guess(self):
        r = extract("本合同仅约定总价为人民币 100 元。")
        qty = field(r, "quantity")
        self.assertFalse(qty["found"])
        self.assertEqual(qty["value"], "")
        self.assertIn("未写", qty["note"])

    def test_conflicting_renewal_is_flagged_not_guessed(self):
        # 正文说不续、附件说自动续：不许抢一个答案，必须标冲突（Reviewer P2-3）
        r = extract("本订单不自动续约。附件：其他服务自动续约 12 个月。")
        renew = field(r, "renewal")
        self.assertTrue(renew["conflict"])
        self.assertIsNone(renew["auto_renew"])
        self.assertIn("另有", renew["value"])
        self.assertIn("人工确认", renew["note"])

    def test_double_negative_renewal_is_positive(self):
        r = extract("任何一方不终止自动续约的，视为续约。")
        renew = field(r, "renewal")
        self.assertTrue(renew["auto_renew"])
        self.assertFalse(renew["conflict"])

    def test_scope_refuses_price_judgement(self):
        r = extract(read("order-form-sample.txt"))
        self.assertIn("不做价格高低判断", r["scope"])

    def test_non_order_form_not_extracted(self):
        from src.report import render_json
        from src.doc_type import classify
        text = read("asana-terms.txt")
        j = render_json(text, [], classify(text))
        self.assertIsNone(j["business_terms"])


if __name__ == "__main__":
    unittest.main()
