"""M4 两版对比：同一 title 的上一份 review 与当前版的风险/条款差异。"""
import gc
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TMP = ROOT / "data" / "tmp"
TEST_DB = TMP / "_compare_test.db"


class CompareTest(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        self._old = store.DB_PATH
        store.DB_PATH = TEST_DB
        store.init_db()
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO users (id,email,name,pw_hash,created_at) VALUES (?,?,?,?,?)",
                ("u_cmp", "cmp@example.com", "对比测试", "x", 0),
            )

    def tearDown(self):
        store.DB_PATH = self._old
        gc.collect()
        TEST_DB.unlink(missing_ok=True)

    def save(self, title, rules, high=2, mid=1, low=0, score=60):
        return store.save_review("u_cmp", {
            "title": title, "report": {}, "verdict": "需谈判",
            "risk_score": score, "high": high, "mid": mid, "low": low, "total": high + mid + low,
            "items": [{"rule_id": r, "kept": True} for r in rules],
        })

    def test_same_title_compare_lists_resolved_and_added(self):
        first = self.save("同一份 SaaS 协议", ["R01", "R02", "R03"], high=3, score=72)
        second = self.save("同一份 SaaS 协议", ["R03", "R04"], high=1, score=48)
        d = store.compare_with_previous(second, "u_cmp")
        self.assertTrue(d["available"])
        self.assertEqual(d["previous"]["id"], first)
        self.assertEqual(d["resolved"], ["R01", "R02"])
        self.assertEqual(d["added"], ["R04"])
        self.assertEqual((d["previous"]["risk_score"], d["current"]["risk_score"]), (72, 48))
        self.assertEqual((d["previous"]["high"], d["current"]["high"]), (3, 1))

    def test_no_previous_returns_available_false(self):
        only = self.save("只有一份", ["R01"])
        self.assertEqual(store.compare_with_previous(only, "u_cmp"), {"available": False})

    def test_other_title_is_not_used_as_previous(self):
        self.save("另一份合同", ["R01"])
        cur = self.save("这一份合同", ["R01"])
        self.assertEqual(store.compare_with_previous(cur, "u_cmp"), {"available": False})

    def test_dropped_items_do_not_count_as_hits(self):
        first = self.save("草稿合同", ["R01", "R02"])
        # 上一版里 R02 被模型删掉（kept=0），不算命中
        with store.connect() as conn:
            conn.execute("UPDATE review_items SET kept = 0 WHERE review_id = ? AND rule_id = 'R02'", (first,))
        cur = self.save("草稿合同", ["R01"])
        d = store.compare_with_previous(cur, "u_cmp")
        self.assertTrue(d["available"])
        self.assertEqual(d["resolved"], [])


if __name__ == "__main__":
    unittest.main()
