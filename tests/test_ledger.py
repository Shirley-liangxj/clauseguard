"""合同台账（⑫）与到期提醒（⑩）：旧库迁移、到期日/金额设置、统计与排序。

这些用例只碰 sqlite 临时库，不联网、不动真实数据。
"""
import gc
import pathlib
import sqlite3
import sys
import unittest
import uuid
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TMP = ROOT / "data" / "tmp"
TEST_DB = TMP / "_ledger_test.db"

OLD_SCHEMA = """
CREATE TABLE reviews (
    id TEXT PRIMARY KEY, user_id TEXT, title TEXT, vendor TEXT, source TEXT,
    doc_type TEXT, chars INTEGER, verdict TEXT, risk_score INTEGER, total INTEGER,
    high INTEGER, mid INTEGER, low INTEGER, mode TEXT, elapsed_ms INTEGER,
    status TEXT NOT NULL DEFAULT 'open', text TEXT, report TEXT, created_at REAL
);
"""


def _payload(title: str, **kw) -> dict:
    base = {"title": title, "vendor": "测试供应商", "verdict": "negotiate",
            "risk_score": 50, "total": 1, "high": 1, "mid": 0, "low": 0, "items": []}
    base.update(kw)
    return base


class LedgerTest(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        self._old = store.DB_PATH
        store.DB_PATH = TEST_DB
        store.init_db()

    def tearDown(self):
        store.DB_PATH = self._old
        gc.collect()
        TEST_DB.unlink(missing_ok=True)

    def test_init_db_migrates_old_table(self):
        """旧库没有 due_date/amount，init_db 后要补上，且旧数据不丢。"""
        alt = TMP / f"_ledger_old_{uuid.uuid4().hex[:6]}.db"
        conn = sqlite3.connect(alt)
        conn.executescript(OLD_SCHEMA)
        conn.execute("INSERT INTO reviews (id,user_id,title,verdict,risk_score,total,high,mid,low,"
                     "status,created_at) VALUES ('old1','u1','旧合同','pass',10,0,0,0,0,'open',0)")
        conn.commit()
        conn.close()

        old_path = store.DB_PATH
        store.DB_PATH = alt
        try:
            store.init_db()
            with store.connect() as c:
                cols = [r[1] for r in c.execute("PRAGMA table_info(reviews)")]
                row = c.execute("SELECT title, due_date, amount FROM reviews WHERE id='old1'").fetchone()
        finally:
            store.DB_PATH = old_path
            gc.collect()
            try:
                alt.unlink(missing_ok=True)
            except PermissionError:  # Windows：sqlite 连接未显式关闭时文件仍被占，交给系统临时目录回收
                pass

        self.assertIn("due_date", cols)
        self.assertIn("amount", cols)
        self.assertEqual(row["title"], "旧合同")
        self.assertIsNone(row["due_date"])
        self.assertIsNone(row["amount"])

    def test_set_due_and_validate(self):
        rid = store.save_review("u1", _payload("A 合同"))
        ok, err = store.set_review_due(rid, (date.today() + timedelta(days=30)).isoformat(), 12000, "u1")
        self.assertTrue(ok, err)
        r = store.get_review(rid, "u1")
        self.assertEqual(r["amount"], 12000)
        self.assertEqual(store.days_left(r["due_date"]), 30)

        # 格式错 / 金额为负 / 不是自己的记录，都要拒绝
        self.assertFalse(store.set_review_due(rid, "2026/01/01", None, "u1")[0])
        self.assertFalse(store.set_review_due(rid, "", -1, "u1")[0])
        self.assertFalse(store.set_review_due(rid, "", None, "someone-else")[0])
        # 空到期日 = 清空，金额可以单独留着
        ok, _ = store.set_review_due(rid, "", 12000, "u1")
        self.assertTrue(ok)
        self.assertIsNone(store.get_review(rid, "u1")["due_date"])

    def test_days_left(self):
        today = date.today()
        self.assertEqual(store.days_left(today.isoformat()), 0)
        self.assertEqual(store.days_left((today - timedelta(days=3)).isoformat()), -3)
        self.assertIsNone(store.days_left(""))
        self.assertIsNone(store.days_left("2026-13-40"))

    def test_ledger_stats_and_order(self):
        soon = store.save_review("u1", _payload("马上到期", amount=10000,
                                                due_date=(date.today() + timedelta(days=10)).isoformat()))
        late = store.save_review("u1", _payload("已经过期", amount=2000,
                                               due_date=(date.today() - timedelta(days=5)).isoformat()))
        store.save_review("u1", _payload("没设到期日"))
        store.save_review("u2", _payload("别人的合同", amount=99999,
                                        due_date=(date.today() + timedelta(days=1)).isoformat()))

        led = store.ledger("u1", horizon=90)
        s = led["stats"]
        self.assertEqual(s["contracts"], 3)          # 只算自己的
        self.assertEqual(s["expiring"], 1)           # 90 天内（10 天）
        self.assertEqual(s["overdue"], 1)
        self.assertEqual(s["no_due"], 1)
        self.assertEqual(s["amount_total"], 12000)
        self.assertEqual(s["unsigned"], 3)
        self.assertEqual(s["high_risk"], 3)
        self.assertEqual([x["id"] for x in led["expiring"]], [soon])
        self.assertEqual([x["id"] for x in led["overdue"]], [late])

        # 行按到期日升序，未设到期日的排最后
        ids = [r["id"] for r in led["rows"]]
        self.assertEqual(ids[0], late)
        self.assertEqual(ids[1], soon)
        self.assertEqual(ids[-1], [r["id"] for r in led["rows"] if r["due_date"] is None][0])

        # horizon 收紧到 5 天：10 天后那份就不算"临期"了
        self.assertEqual(store.ledger("u1", horizon=5)["stats"]["expiring"], 0)


if __name__ == "__main__":
    unittest.main()
